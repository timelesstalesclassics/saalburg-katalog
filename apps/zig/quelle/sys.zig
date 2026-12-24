//! Dateien, Pfade und Prozesse der Zig-App: dünne Hüllen um Systemaufrufe (nur Linux, ohne libc).

const std = @import("std");
pub const linux = std.os.linux;
pub const Allocator = std.mem.Allocator;
pub const Text = []const u8;

pub fn ok(r: usize) bool {
    return linux.errno(r) == .SUCCESS;
}

pub fn schreiben(fd: i32, daten: Text) bool {
    var rest = daten;
    while (rest.len > 0) {
        const n = linux.write(fd, rest.ptr, rest.len);
        switch (linux.errno(n)) {
            .SUCCESS => rest = rest[n..],
            .INTR => {},
            else => return false,
        }
    }
    return true;
}

pub fn monoMs() u64 {
    var t: linux.timespec = undefined;
    _ = linux.clock_gettime(.MONOTONIC, &t);
    return @as(u64, @intCast(t.sec)) * 1000 + @as(u64, @intCast(t.nsec)) / 1_000_000;
}

pub fn wandSekunden() i64 {
    var t: linux.timespec = undefined;
    _ = linux.clock_gettime(.REALTIME, &t);
    return t.sec;
}

pub fn schlafen(ms: u64) void {
    const t: linux.timespec = .{ .sec = @intCast(ms / 1000), .nsec = @intCast(ms % 1000 * 1_000_000) };
    _ = linux.nanosleep(&t, null);
}

// ---------------------------------------------------------------------------
// Dateien
// ---------------------------------------------------------------------------

pub const Art = enum { datei, ordner, link, anderes };
pub const Stand = struct { art: Art, rechte: u16, groesse: u64, geaendert: i64 };

pub fn stand(a: Allocator, pfad: Text, folgen: bool) !?Stand {
    const p = try a.dupeSentinel(u8, pfad, 0);
    defer a.free(p);
    var st: linux.Statx = undefined;
    const flags: u32 = if (folgen) 0 else linux.AT.SYMLINK_NOFOLLOW;
    if (!ok(linux.statx(linux.AT.FDCWD, p, flags, linux.STATX.BASIC_STATS, &st))) return null;
    return .{
        .art = switch (st.mode & linux.S.IFMT) {
            linux.S.IFREG => .datei,
            linux.S.IFDIR => .ordner,
            linux.S.IFLNK => .link,
            else => .anderes,
        },
        .rechte = @intCast(st.mode & 0o7777),
        .groesse = st.size,
        .geaendert = st.mtime.sec,
    };
}

pub fn istOrdner(a: Allocator, pfad: Text) !bool {
    const s = try stand(a, pfad, true) orelse return false;
    return s.art == .ordner;
}

pub fn istDatei(a: Allocator, pfad: Text) !bool {
    const s = try stand(a, pfad, true) orelse return false;
    return s.art == .datei;
}

/// Ausführbare Datei?
pub fn startbar(a: Allocator, pfad: Text) !bool {
    const p = try a.dupeSentinel(u8, pfad, 0);
    defer a.free(p);
    return try istDatei(a, pfad) and ok(linux.access(p, linux.X_OK));
}

/// Anfang einer Datei (höchstens grenze Bytes); null, wenn sie nicht lesbar ist
pub fn lesen(a: Allocator, pfad: Text, grenze: usize) !?Text {
    const p = try a.dupeSentinel(u8, pfad, 0);
    defer a.free(p);
    const r = linux.open(p, .{ .ACCMODE = .RDONLY, .CLOEXEC = true, .NONBLOCK = true }, 0);
    if (!ok(r)) return null;
    const fd: i32 = @intCast(r);
    defer _ = linux.close(fd);
    const puffer = try a.alloc(u8, grenze);
    var n: usize = 0;
    while (n < puffer.len) {
        const k = linux.read(fd, puffer.ptr + n, puffer.len - n);
        switch (linux.errno(k)) {
            .SUCCESS => if (k == 0) break else {
                n += k;
            },
            .INTR => {},
            else => return null,
        }
    }
    return puffer[0..n];
}

/// Ordner samt fehlenden Eltern anlegen
pub fn ordnerAnlegen(a: Allocator, pfad: Text, rechte: u32) !void {
    if (try istOrdner(a, pfad)) return;
    if (std.fs.path.dirname(pfad)) |eltern| try ordnerAnlegen(a, eltern, rechte);
    _ = linux.mkdirat(linux.AT.FDCWD, try a.dupeSentinel(u8, pfad, 0), rechte);
}

/// Namen in einem Ordner, sortiert, ohne „.“ und „..“; leer, wenn er nicht lesbar ist
pub fn namen(a: Allocator, pfad: Text) ![]Text {
    var liste: std.ArrayList(Text) = .empty;
    const r = linux.open(try a.dupeSentinel(u8, pfad, 0), .{ .ACCMODE = .RDONLY, .DIRECTORY = true, .CLOEXEC = true }, 0);
    if (!ok(r)) return liste.items;
    const fd: i32 = @intCast(r);
    defer _ = linux.close(fd);
    var puffer: [8192]u8 align(8) = undefined;
    while (true) {
        const n = linux.getdents64(fd, &puffer, puffer.len);
        if (!ok(n) or n == 0) break;
        var pos: usize = 0;
        while (pos < n) {
            const laenge = std.mem.readInt(u16, puffer[pos + 16 ..][0..2], .little);
            const name = std.mem.sliceTo(puffer[pos + 19 .. pos + laenge], 0);
            pos += laenge;
            if (std.mem.eql(u8, name, ".") or std.mem.eql(u8, name, "..")) continue;
            try liste.append(a, try a.dupe(u8, name));
        }
    }
    std.mem.sort(Text, liste.items, {}, struct {
        fn vor(_: void, x: Text, y: Text) bool {
            return std.mem.lessThan(u8, x, y);
        }
    }.vor);
    return liste.items;
}

pub fn verbinden(a: Allocator, ordner: Text, name: Text) !Text {
    if (name.len == 0) return ordner;
    if (ordner.len == 0) return name;
    if (std.mem.endsWith(u8, ordner, "/")) return std.mem.concat(a, u8, &.{ ordner, name });
    return std.mem.concat(a, u8, &.{ ordner, "/", name });
}

/// Größe aller Dateien unter pfad (Links werden nicht verfolgt)
pub fn umfang(a: Allocator, pfad: Text) !u64 {
    var summe: u64 = 0;
    for (try namen(a, pfad)) |n| {
        const p = try verbinden(a, pfad, n);
        const s = try stand(a, p, false) orelse continue;
        summe += if (s.art == .ordner) try umfang(a, p) else s.groesse;
    }
    return summe;
}

/// Ordner mit Inhalt löschen (Links selbst, nie ihr Ziel)
pub fn loeschen(a: Allocator, pfad: Text) !void {
    const s = try stand(a, pfad, false) orelse return;
    const p = try a.dupeSentinel(u8, pfad, 0);
    if (s.art != .ordner) {
        _ = linux.unlinkat(linux.AT.FDCWD, p, 0);
        return;
    }
    for (try namen(a, pfad)) |n| try loeschen(a, try verbinden(a, pfad, n));
    _ = linux.unlinkat(linux.AT.FDCWD, p, linux.AT.REMOVEDIR);
}

/// Absoluter Pfad ohne Links, „.“ und „..“. Was es nicht gibt, bleibt stehen, wie es ist.
pub fn echterPfad(a: Allocator, pfad: Text) !Text {
    std.debug.assert(std.mem.startsWith(u8, pfad, "/"));
    var fertig: std.ArrayList(u8) = .empty;
    var offen: Text = pfad;
    var links: u32 = 0;
    while (offen.len > 0) {
        const ende = std.mem.indexOfScalar(u8, offen, '/') orelse offen.len;
        const teil = offen[0..ende];
        offen = if (ende < offen.len) offen[ende + 1 ..] else "";
        if (teil.len == 0 or std.mem.eql(u8, teil, ".")) continue;
        const vorher = fertig.items.len;
        if (std.mem.eql(u8, teil, "..")) {
            fertig.shrinkRetainingCapacity(std.mem.lastIndexOfScalar(u8, fertig.items, '/') orelse 0);
            continue;
        }
        try fertig.append(a, '/');
        try fertig.appendSlice(a, teil);
        var ziel: [4096]u8 = undefined;
        const r = linux.readlink(try a.dupeSentinel(u8, fertig.items, 0), &ziel, ziel.len);
        if (!ok(r)) continue;
        links += 1;
        if (links > 40) return error.ZuVieleLinks;
        fertig.shrinkRetainingCapacity(if (ziel[0] == '/') 0 else vorher);
        offen = try std.mem.concat(a, u8, &.{ ziel[0..r], "/", offen });
    }
    if (fertig.items.len == 0) return "/";
    return fertig.items;
}

/// Liegt pfad in ordner (oder ist er es)? Beide ohne Links (echterPfad).
pub fn liegtIn(pfad: Text, ordner: Text) bool {
    if (std.mem.eql(u8, pfad, ordner)) return true;
    return std.mem.startsWith(u8, pfad, ordner) and pfad.len > ordner.len and pfad[ordner.len] == '/';
}

/// Ordner des Pakets: das Programm liegt in <paket>/werkzeug/
pub fn paket(a: Allocator) !Text {
    var b: [4096]u8 = undefined;
    const r = linux.readlink("/proc/self/exe", &b, b.len);
    if (!ok(r)) return error.PaketUnbekannt;
    const werkzeug = std.fs.path.dirname(b[0..r]) orelse return error.PaketUnbekannt;
    return a.dupe(u8, std.fs.path.dirname(werkzeug) orelse return error.PaketUnbekannt);
}

// ---------------------------------------------------------------------------
// Umgebung
// ---------------------------------------------------------------------------

pub const Umgebung = struct {
    eintraege: []const [*:0]const u8,

    pub fn lesen_(a: Allocator, block: anytype) !Umgebung {
        var l: std.ArrayList([*:0]const u8) = .empty;
        for (block) |z| try l.append(a, z orelse break);
        return .{ .eintraege = l.items };
    }

    pub fn wert(u: Umgebung, name: Text) ?Text {
        for (u.eintraege) |z| {
            const t = std.mem.span(z);
            if (t.len > name.len and t[name.len] == '=' and std.mem.startsWith(u8, t, name)) return t[name.len + 1 ..];
        }
        return null;
    }

    pub fn home(u: Umgebung) Text {
        const h = u.wert("HOME") orelse return "/";
        return if (std.mem.startsWith(u8, h, "/")) h else "/";
    }

    pub fn cache(u: Umgebung, a: Allocator) !Text {
        if (u.wert("XDG_CACHE_HOME")) |c| if (std.mem.startsWith(u8, c, "/")) return c;
        return verbinden(a, u.home(), ".cache");
    }

    /// Für execve, mit ersetzten oder ergänzten Werten {Name, Wert}
    pub fn mit(u: Umgebung, a: Allocator, neu: []const [2]Text) ![:null]?[*:0]const u8 {
        var l: std.ArrayList(?[*:0]const u8) = .empty;
        for (u.eintraege) |z| {
            const t = std.mem.span(z);
            const name = t[0 .. std.mem.indexOfScalar(u8, t, '=') orelse t.len];
            for (neu) |n| {
                if (std.mem.eql(u8, n[0], name)) break;
            } else try l.append(a, z);
        }
        for (neu) |n| try l.append(a, (try std.mem.concatWithSentinel(a, u8, &.{ n[0], "=", n[1] }, 0)).ptr);
        return l.toOwnedSliceSentinel(a, null);
    }
};

pub fn argumente(a: Allocator, liste: []const Text) ![:null]?[*:0]const u8 {
    const v = try a.allocSentinel(?[*:0]const u8, liste.len, null);
    for (liste, v) |t, *z| {
        if (std.mem.indexOfScalar(u8, t, 0) != null) return error.Nullzeichen;
        z.* = (try a.dupeSentinel(u8, t, 0)).ptr;
    }
    return v;
}

// ---------------------------------------------------------------------------
// Befehle mit Zeitlimit
// ---------------------------------------------------------------------------

/// So viele Bytes Ausgabe bleiben höchstens (Anfang und Ende je die Hälfte bis das Ganze)
const ROH_MAX = 8 << 20;

pub const Ergebnis = struct {
    /// Rückgabewert; negativ: durch dieses Signal beendet
    rc: i32,
    ausgabe: Text,
    dauer_ms: u64,
    abgebrochen: bool,

    pub fn gut(e: Ergebnis) bool {
        return e.rc == 0 and !e.abgebrochen;
    }
};

pub const Auftrag = struct {
    befehl: []const Text,
    ordner: Text,
    umgebung: [:null]?[*:0]const u8,
    limit_s: u64,
    eingabe: ?Text = null,
    /// Wird alle 15 s mit den vergangenen Sekunden gerufen
    takt: ?*const fn (u64) void = null,
};

const Sammler = struct {
    a: Allocator,
    fd: i32,
    offen: bool = true,
    anfang: std.ArrayList(u8) = .empty,
    ende: std.ArrayList(u8) = .empty,
    gesamt: u64 = 0,

    /// Wartet höchstens ms auf Ausgabe und liest einen Block
    fn runde(s: *Sammler, ms: i32, rein: ?*Eingabe) !void {
        var p: [2]linux.pollfd = undefined;
        var n: usize = 0;
        if (s.offen) {
            p[n] = .{ .fd = s.fd, .events = linux.POLL.IN, .revents = 0 };
            n += 1;
        }
        const mit_eingabe = rein != null and rein.?.fd >= 0;
        if (mit_eingabe) {
            p[n] = .{ .fd = rein.?.fd, .events = linux.POLL.OUT, .revents = 0 };
            n += 1;
        }
        const r = linux.poll(&p, @intCast(n), if (s.offen) ms else @min(ms, 10));
        if (!ok(r) or r == 0) return;
        if (mit_eingabe and p[n - 1].revents != 0) rein.?.schieben();
        if (!s.offen or p[0].revents == 0) return;
        var block: [65536]u8 = undefined;
        const k = linux.read(s.fd, &block, block.len);
        if (linux.errno(k) == .INTR) return;
        if (!ok(k) or k == 0) {
            s.offen = false;
            return;
        }
        s.gesamt += k;
        if (s.anfang.items.len < ROH_MAX / 2) return s.anfang.appendSlice(s.a, block[0..k]);
        try s.ende.appendSlice(s.a, block[0..k]);
        if (s.ende.items.len > ROH_MAX) {
            const bleibt = ROH_MAX / 2;
            std.mem.copyForwards(u8, s.ende.items[0..bleibt], s.ende.items[s.ende.items.len - bleibt ..]);
            s.ende.shrinkRetainingCapacity(bleibt);
        }
    }

    fn text(s: *Sammler) !Text {
        if (s.ende.items.len == 0) return s.anfang.items;
        return std.fmt.allocPrint(s.a, "{s}\n… ({d} Bytes ausgelassen) …\n{s}", .{ s.anfang.items, s.gesamt - s.anfang.items.len - s.ende.items.len, s.ende.items });
    }
};

const Eingabe = struct {
    fd: i32,
    rest: Text,

    fn schieben(e: *Eingabe) void {
        const n = linux.write(e.fd, e.rest.ptr, e.rest.len);
        switch (linux.errno(n)) {
            .SUCCESS => e.rest = e.rest[n..],
            .INTR, .AGAIN => return,
            else => e.rest = "",
        }
        if (e.rest.len == 0) e.zu();
    }

    fn zu(e: *Eingabe) void {
        if (e.fd >= 0) _ = linux.close(e.fd);
        e.fd = -1;
    }
};

fn sigpipe(ignorieren: bool) void {
    const h: linux.Sigaction = .{
        .handler = .{ .handler = if (ignorieren) linux.SIG.IGN else linux.SIG.DFL },
        .mask = linux.sigemptyset(),
        .flags = 0,
    };
    _ = linux.sigaction(.PIPE, &h, null);
}

/// Beendet die Prozessgruppe: Bitte, nach 3 s hart. Liest dabei weiter mit.
fn gruppeBeenden(gruppe: i32, status: *?i32, s: *Sammler) !void {
    for ([_]linux.SIG{ .TERM, .KILL }) |sig| {
        if (linux.errno(linux.kill(-gruppe, sig)) == .SRCH) return;
        const bis = monoMs() + 3000;
        while (monoMs() < bis) {
            try s.runde(50, null);
            ernten(gruppe, status);
            if (status.* != null and linux.errno(linux.kill(-gruppe, @fromBackingInt(@as(u32, 0)))) == .SRCH) return;
        }
    }
}

fn ernten(pid: i32, status: *?i32) void {
    if (status.* != null) return;
    var w: i32 = 0;
    const r = linux.waitpid(pid, &w, linux.W.NOHANG);
    if (!ok(r) or r == 0) return;
    const signal = w & 0x7f;
    status.* = if (signal == 0) (w >> 8) & 0xff else -signal;
}

/// Startet den Befehl in eigener Sitzung und Prozessgruppe; stdout und stderr zusammen.
/// Fehler beim Start (Programm fehlt …): error.StartFehler
pub fn ausfuehren(a: Allocator, auf: Auftrag) !Ergebnis {
    const argv = try argumente(a, auf.befehl);
    const ordner = try a.dupeSentinel(u8, auf.ordner, 0);
    const t0 = monoMs();
    var aus: [2]i32 = undefined;
    var ein: [2]i32 = .{ -1, -1 };
    var meldung: [2]i32 = undefined;
    if (!ok(linux.pipe2(&aus, .{ .CLOEXEC = true }))) return error.StartFehler;
    defer _ = linux.close(aus[0]);
    if (!ok(linux.pipe2(&meldung, .{ .CLOEXEC = true }))) {
        _ = linux.close(aus[1]);
        return error.StartFehler;
    }
    defer _ = linux.close(meldung[0]);
    if (auf.eingabe != null) {
        if (!ok(linux.pipe2(&ein, .{ .CLOEXEC = true }))) ein = .{ -1, -1 };
    }
    if (ein[0] < 0) {
        const r = linux.open("/dev/null", .{ .ACCMODE = .RDONLY, .CLOEXEC = true }, 0);
        if (ok(r)) ein[0] = @intCast(r);
    }
    sigpipe(true);
    const f = linux.fork();
    if (ok(f) and f == 0) {
        _ = linux.setsid();
        sigpipe(false);
        _ = linux.dup2(ein[0], 0);
        _ = linux.dup2(aus[1], 1);
        _ = linux.dup2(aus[1], 2);
        if (ok(linux.chdir(ordner))) _ = linux.execve(argv[0].?, argv, auf.umgebung);
        _ = linux.write(meldung[1], "x", 1);
        linux.exit_group(127);
    }
    _ = linux.close(aus[1]);
    _ = linux.close(meldung[1]);
    if (ein[0] >= 0) _ = linux.close(ein[0]);
    var rein: Eingabe = .{ .fd = ein[1], .rest = auf.eingabe orelse "" };
    defer rein.zu();
    if (!ok(f)) return error.StartFehler;
    const pid: i32 = @intCast(f);
    // Das Rohr schließt sich beim gelungenen execve von selbst; sonst kommt ein Byte
    var b: [1]u8 = undefined;
    while (true) {
        const n = linux.read(meldung[0], &b, 1);
        if (linux.errno(n) == .INTR) continue;
        if (ok(n) and n == 1) {
            var w: i32 = 0;
            _ = linux.waitpid(pid, &w, 0);
            return error.StartFehler;
        }
        break;
    }
    if (rein.fd >= 0) {
        if (rein.rest.len == 0) rein.zu() else {
            const nicht_warten: u32 = @bitCast(linux.O{ .ACCMODE = .WRONLY, .NONBLOCK = true });
            _ = linux.fcntl(rein.fd, linux.F.SETFL, nicht_warten);
        }
    }

    var s: Sammler = .{ .a = a, .fd = aus[0] };
    var status: ?i32 = null;
    var abgebrochen = false;
    var naechster: u64 = 15_000;
    while (true) {
        try s.runde(100, &rein);
        ernten(pid, &status);
        if (status != null) break;
        const seit = monoMs() - t0;
        if (seit > auf.limit_s * 1000) {
            abgebrochen = true;
            break;
        }
        if (seit >= naechster) {
            naechster = seit + 15_000;
            if (auf.takt) |t| t(seit / 1000);
        }
    }
    // Auch Kinder, die noch laufen (z. B. ein Hintergrundprozess), mit beenden
    try gruppeBeenden(pid, &status, &s);
    const bis = monoMs() + 5000;
    while (s.offen and monoMs() < bis) try s.runde(100, null);
    return .{ .rc = status orelse -9, .ausgabe = try s.text(), .dauer_ms = monoMs() - t0, .abgebrochen = abgebrochen };
}

// ---------------------------------------------------------------------------
// Text
// ---------------------------------------------------------------------------

/// Gültiges UTF-8: jedes ungültige Byte wird zu U+FFFD
pub fn sauber(a: Allocator, roh: Text) !Text {
    if (std.unicode.utf8ValidateSlice(roh)) return roh;
    var l: std.ArrayList(u8) = .empty;
    var i: usize = 0;
    while (i < roh.len) {
        const n = std.unicode.utf8ByteSequenceLength(roh[i]) catch 0;
        if (n > 0 and i + n <= roh.len and std.unicode.utf8ValidateSlice(roh[i..][0..n])) {
            try l.appendSlice(a, roh[i..][0..n]);
            i += n;
        } else {
            try l.appendSlice(a, "\u{FFFD}");
            i += 1;
        }
    }
    return l.items;
}

/// Byte-Stelle nach n Zeichen (text ist gültiges UTF-8)
fn stelle(text: Text, n: usize) usize {
    var i: usize = 0;
    var k: usize = 0;
    while (k < n and i < text.len) : (k += 1) i += std.unicode.utf8ByteSequenceLength(text[i]) catch 1;
    return i;
}

/// Kürzt auf grenze Zeichen: ein Drittel vom Anfang, der Rest vom Ende
pub fn kuerzen(a: Allocator, text: Text, grenze: usize) !Text {
    const zeichen = std.unicode.utf8CountCodepoints(text) catch text.len;
    if (zeichen <= grenze) return text;
    const vorne = grenze / 3;
    const hinten = grenze - vorne;
    return std.fmt.allocPrint(a, "{s}\n… ({d} Zeichen ausgelassen) …\n{s}", .{ text[0..stelle(text, vorne)], zeichen - grenze, text[stelle(text, zeichen - hinten)..] });
}

pub const RAND = " \t\r\n\x0b\x0c";

test "echterPfad: ohne Links, .. und ." {
    var arena: std.heap.ArenaAllocator = .init(std.testing.allocator);
    defer arena.deinit();
    const a = arena.allocator();
    try std.testing.expectEqualStrings("/gibt/nicht", try echterPfad(a, "/gibt/./es/../nicht/"));
    try std.testing.expectEqualStrings("/", try echterPfad(a, "/../.."));
    try std.testing.expect(liegtIn("/a/b", "/a"));
    try std.testing.expect(!liegtIn("/ab", "/a"));
}

test "kuerzen zählt Zeichen, sauber ersetzt Ungültiges" {
    var arena: std.heap.ArenaAllocator = .init(std.testing.allocator);
    defer arena.deinit();
    const a = arena.allocator();
    try std.testing.expectEqualStrings("ä\n… (1 Zeichen ausgelassen) …\nüß", try kuerzen(a, "äöüß", 3));
    try std.testing.expectEqualStrings("a\u{FFFD}b", try sauber(a, "a\xffb"));
}

test "ausfuehren: Rückgabewert, Eingabe, Zeitlimit, Startfehler" {
    var arena: std.heap.ArenaAllocator = .init(std.testing.allocator);
    defer arena.deinit();
    const a = arena.allocator();
    const u = try (Umgebung{ .eintraege = &.{"PATH=/usr/bin:/bin"} }).mit(a, &.{});
    const e = try ausfuehren(a, .{ .befehl = &.{ "/bin/sh", "-c", "read x; echo \"[$x]\"; exit 3" }, .ordner = "/", .umgebung = u, .limit_s = 10, .eingabe = "hallo\n" });
    try std.testing.expectEqual(@as(i32, 3), e.rc);
    try std.testing.expectEqualStrings("[hallo]\n", e.ausgabe);
    const z = try ausfuehren(a, .{ .befehl = &.{ "/bin/sh", "-c", "echo los; sleep 30" }, .ordner = "/", .umgebung = u, .limit_s = 1 });
    try std.testing.expect(z.abgebrochen and z.dauer_ms < 5000);
    try std.testing.expectEqualStrings("los\n", z.ausgabe);
    try std.testing.expectError(error.StartFehler, ausfuehren(a, .{ .befehl = &.{"/gibt/es/nicht"}, .ordner = "/", .umgebung = u, .limit_s = 1 }));
}
