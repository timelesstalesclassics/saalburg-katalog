//! Rechenaufträge für Apps – Baustein zum Kopieren (Zig 0.16).
//! Beschreibung: PLATTFORM.md, Abschnitt 20 „Rechenaufträge für Apps“.
//!
//! Eine App mit `auslagern = ja` in der app.conf (und eingeschaltetem Recht) gibt Rechenarbeit an
//! einen gekoppelten Saalburg-Rechner: ein Programm aus ihrem Paket, Dateien aus Paket und
//! Datenordner; das Ergebnis kommt nach `$HOME/auslagern/<nr>/`. Geht das gerade nicht (kein
//! Recht, aus, kein Rechner gekoppelt, keiner nimmt an), antwortet Saalburg „nicht verfügbar“ –
//! dann rechnet die App selbst.
//!
//!   var speicher: [64 * 1024]u8 = undefined;
//!   switch (rechnen.starten(.{ .programm = "mein-programm", .args = &.{ "kachel", "0" },
//!                              .dateien = &.{"daten/eingabe.bin"} }, &speicher, .{})) {
//!       .ok => |a| merken(a.nr),                    // a.nr.text() = "h12345-abcd"
//!       .nicht_verfuegbar => |grund| selbstRechnen(grund),
//!       .fehler => |text| melden(text),
//!   }
//!   // später (z. B. alle paar Sekunden, in einem eigenen Thread):
//!   switch (rechnen.abholen(nr.text(), &speicher, .{})) {
//!       .ok => |ab| if (ab.fertig) auswerten(ab.ordner, ab.code),   // ab.ordner/ergebnis/…
//!       else => {},
//!   }
//!
//! Speicher: Jede Funktion bekommt einen Puffer des Aufrufers (`speicher`) und braucht sonst
//! nichts – keine Allokation auf dem Heap. Was sie zurückgibt (Texte, Listen), zeigt in diesen
//! Puffer und gilt bis zum nächsten Aufruf mit demselben Puffer. 16 KB reichen für alles außer
//! langen Listen (`rechner` mit vielen Rechnern, `status` mit vielen Aufträgen: 64 KB).
//! Zu klein: `.fehler` mit „Puffer zu klein“.
//!
//! Warten: Jede Funktion wartet auf die Antwort (eine Verbindung zum Dienst der Oberfläche je
//! Aufruf). `rechner` fragt jeden gekoppelten Rechner (bis ~30 s, wenn einer aus ist), `starten`
//! schickt die Dateien (je nach Größe länger). In einer App mit Fenster in einem eigenen Thread
//! aufrufen, damit die Ereignisschleife weiterläuft.
//!
//! Nur Systemaufrufe (std.os.linux): geht mit und ohne libc. Prüfen: zig test saalburg_rechnen.zig

const std = @import("std");
const linux = std.os.linux;

/// Dienst der Oberfläche (so steht er auch in $SAALBURG_DIENST)
pub const DIENST = "/run/wayland/saalburg-dienst";
/// Schnittstelle, die dieser Baustein spricht (Rechnerliste.schnittstelle)
pub const SCHNITTSTELLE = 1;

/// Ergebnis jeder Anfrage: ok, nicht verfügbar (App rechnet selbst; Text = Grund) oder Fehler
/// (z. B. Datei nicht erlaubt, Grenze überschritten, Auftrag unbekannt; Text = Grund).
pub fn Antwort(comptime T: type) type {
    return union(enum) { ok: T, nicht_verfuegbar: []const u8, fehler: []const u8 };
}

pub const Optionen = struct {
    /// Pfad des Dienstes (Vorgabe passt in der Sandbox jeder App)
    dienst: []const u8 = DIENST,
    /// Höchstens so lange auf die Antwort warten (0: ohne Grenze)
    frist_s: u32 = 0,
};

pub const Grenzen = struct {
    ram_mb: u32 = 0,
    kerne: u32 = 0,
    dauer_min: u32 = 0,
    platz_mb: u32 = 0,
    gleichzeitig: u32 = 0,
    /// Priorität „hoch“ dort erlaubt
    hoch: bool = false,
};

/// Grafikkarte des anderen Rechners (ab Saalburg 202612302031 auf beiden Rechnern)
pub const Karte = struct {
    /// „Grafikkarte für Aufträge“ ist dort eingeschaltet
    erlaubt: bool = false,
    /// Kernel-Treiber, z. B. „amdgpu“ oder „i915“
    treiber: []const u8 = "",
    /// eigener Speicher der Karte (0: teilt sich den Arbeitsspeicher oder unbekannt)
    speicher_mb: u32 = 0,
};

pub const Werkzeug = struct {
    kennung: []const u8 = "",
    version: []const u8 = "",
    /// Namen der Modelle, die dort geladen sind
    modelle: []const []const u8 = &.{},
};

pub const Rechner = struct {
    name: []const u8 = "",
    erreichbar: bool = false,
    annehmen: bool = false,
    /// Saalburg-Version dort (gleich wie hier: auch dynamisch gelinkte Programme laufen)
    version: []const u8 = "",
    /// dort läuft etwas, das nicht unterbrochen werden darf (Fräse hat Vorrang)
    fraese: bool = false,
    /// dort arbeitet gerade jemand
    nutzung: bool = false,
    laufend: u32 = 0,
    warteschlange: u32 = 0,
    kerne_rechner: u32 = 0,
    ram_rechner_mb: u32 = 0,
    grenzen: Grenzen = .{},
    /// null: dort keine Grafikkarte oder Saalburg zu alt
    gpu: ?Karte = null,
    /// Werkzeuge der eigenen app.conf, die dort für Aufträge frei sind
    werkzeuge: []const Werkzeug = &.{},
    /// warum nicht verfügbar (leer, wenn verfügbar)
    grund: []const u8 = "",

    pub fn verfuegbar(r: *const Rechner) bool {
        return r.erreichbar and r.annehmen and !r.fraese;
    }
};

pub const Rechnerliste = struct {
    /// Saalburg-Version dieses Rechners
    version: []const u8 = "",
    schnittstelle: u32 = 0,
    /// Name dieses Rechners
    name: []const u8 = "",
    rechner: []const Rechner = &.{},
    hinweis: []const u8 = "",

    /// Erster Rechner, der gerade annimmt (oder null)
    pub fn erster(l: *const Rechnerliste) ?*const Rechner {
        for (l.rechner) |*r| if (r.verfuegbar()) return r;
        return null;
    }
};

pub const Prio = enum { niedrig, normal, hoch };

pub const Auftrag = struct {
    /// Programm aus dem Paket der App: relativ zum Paket („bin/rechne“) oder absolut
    /// („/daten/apps/<kennung>/aktuell/bin/rechne“). Geht als `.programm/<name>` mit und
    /// läuft drüben im Arbeitsordner; ein statisch gelinktes Programm läuft überall.
    programm: []const u8,
    args: []const []const u8 = &.{},
    /// Dateien und Ordner aus dem Datenordner (relativ zu $HOME oder absolut) oder dem Paket
    /// (absolut). Im Arbeitsordner unter ihrem Namen; „ordner/“ (mit /) legt den Inhalt ab.
    dateien: []const []const u8 = &.{},
    /// leer: der erste gekoppelte Rechner, der annimmt
    rechner: []const u8 = "",
    prio: Prio = .niedrig,
    /// ohne Angabe: die Grenzen des Ziels
    ram_mb: ?u32 = null,
    kerne: ?u32 = null,
    dauer_s: ?u32 = null,
    /// true: nur auf einem Rechner, dessen Grafikkarte für Aufträge freigegeben ist
    gpu: ?bool = null,
    /// Werkzeuge aus der eigenen app.conf und Modelle daraus („ki/z-image“), die dort schon geladen
    /// sein müssen (ab Saalburg 202701012234 auf beiden Rechnern)
    werkzeuge: ?[]const []const u8 = null,
    modelle: ?[]const []const u8 = null,
};

/// Nummer eines Auftrags („h12345-abcd“), ohne Puffer aufzuheben
pub const Nr = struct {
    b: [16]u8 = @splat(0),
    n: u8 = 0,

    pub fn text(nr: *const Nr) []const u8 {
        return nr.b[0..nr.n];
    }
    pub fn von(t: []const u8) ?Nr {
        if (!nrGueltig(t)) return null;
        var nr = Nr{ .n = @intCast(t.len) };
        @memcpy(nr.b[0..t.len], t);
        return nr;
    }
};

pub const Gestartet = struct { nr: Nr, eingabe_bytes: u64 = 0, dateien: u32 = 0 };

pub const Stand = enum { wartet, laeuft, angehalten, fertig, abgelehnt, verloren, unbekannt };

pub const Status = struct {
    nr: []const u8 = "",
    rechner: []const u8 = "",
    stand: Stand = .unbekannt,
    /// für Menschen, z. B. „wartet (Platz 1: …)“, „fertig (Rückgabewert 0)“
    zustand: []const u8 = "",
    /// Unix-Zeit der Übergabe
    start: i64 = 0,
    ausgabe: u64 = 0,
    ergebnis: u64 = 0,
};

pub const Abholung = struct {
    nr: []const u8 = "",
    /// false: läuft noch (neue Ausgabe ist trotzdem schon in ausgabe.txt/fehler.txt)
    fertig: bool = false,
    stand: Stand = .unbekannt,
    zustand: []const u8 = "",
    /// Rückgabewert des Programms (null: beendet ohne, z. B. abgebrochen oder Grenze)
    code: ?i32 = null,
    signal: ?i32 = null,
    /// warum Saalburg beendet hat (Höchstdauer, Speichergrenze, abgebrochen …), sonst leer
    grund: []const u8 = "",
    /// $HOME/auslagern/<nr>: ausgabe.txt, fehler.txt, ergebnis/ (neue und geänderte Dateien)
    ordner: []const u8 = "",
    ausgabe_neu: u64 = 0,
    fehler_neu: u64 = 0,
    dateien: u32 = 0,
};

/// Gekoppelte Rechner mit Grenzen und Version. Nicht verfügbar: kein Recht, aus, keiner gekoppelt.
pub fn rechner(speicher: []u8, opt: Optionen) Antwort(Rechnerliste) {
    const text = switch (anfrage(&.{"RECHNEN_RECHNER"}, null, speicher, opt)) {
        .ok => |t| t,
        .nicht_verfuegbar => |g| return .{ .nicht_verfuegbar = g },
        .fehler => |f| return .{ .fehler = f },
    };
    return lesen(Rechnerliste, text, nach(speicher, text));
}

/// Auftrag im Hintergrund übergeben → Nummer. Nicht verfügbar: Ziel aus, Fräse, kein Recht …
pub fn starten(a: Auftrag, speicher: []u8, opt: Optionen) Antwort(Gestartet) {
    const Roh = struct {
        programm: []const u8,
        args: []const []const u8,
        dateien: []const []const u8,
        rechner: []const u8,
        prio: Prio,
        ram_mb: ?u32,
        kerne: ?u32,
        dauer_s: ?u32,
        gpu: ?bool,
        werkzeuge: ?[]const []const u8,
        modelle: ?[]const []const u8,
    };
    const roh = Roh{ .programm = a.programm, .args = a.args, .dateien = a.dateien, .rechner = a.rechner, .prio = a.prio, .ram_mb = a.ram_mb, .kerne = a.kerne, .dauer_s = a.dauer_s, .gpu = a.gpu, .werkzeuge = a.werkzeuge, .modelle = a.modelle };
    const text = switch (anfrage(&.{"RECHNEN_STARTEN "}, roh, speicher, opt)) {
        .ok => |t| t,
        .nicht_verfuegbar => |g| return .{ .nicht_verfuegbar = g },
        .fehler => |f| return .{ .fehler = f },
    };
    const G = struct { nr: []const u8 = "", eingabe_bytes: u64 = 0, dateien: u32 = 0 };
    return switch (lesen(G, text, nach(speicher, text))) {
        .ok => |g| if (Nr.von(g.nr)) |nr| .{ .ok = .{ .nr = nr, .eingabe_bytes = g.eingabe_bytes, .dateien = g.dateien } } else .{ .fehler = "Antwort ohne Nummer" },
        .nicht_verfuegbar => |g| .{ .nicht_verfuegbar = g },
        .fehler => |f| .{ .fehler = f },
    };
}

/// Stand eines Auftrags (nr) oder aller offenen Aufträge dieser App (nr leer)
pub fn status(nr: []const u8, speicher: []u8, opt: Optionen) Antwort([]const Status) {
    if (nr.len > 0 and !nrGueltig(nr)) return .{ .fehler = "Nummer ungültig" };
    const text = switch (anfrage(&.{ if (nr.len > 0) "RECHNEN_STATUS " else "RECHNEN_STATUS", nr }, null, speicher, opt)) {
        .ok => |t| t,
        .nicht_verfuegbar => |g| return .{ .nicht_verfuegbar = g },
        .fehler => |f| return .{ .fehler = f },
    };
    const S = struct { nr: []const u8 = "", rechner: []const u8 = "", stand: []const u8 = "", zustand: []const u8 = "", start: i64 = 0, ausgabe: u64 = 0, ergebnis: u64 = 0 };
    const L = struct { auftraege: []S = &.{} };
    // Gelesen und umgeschrieben wird mit demselben Verteiler (alles hinter der Antwort)
    var fba = std.heap.FixedBufferAllocator.init(nach(speicher, text));
    const l = switch (lesenMit(L, text, &fba)) {
        .ok => |x| x,
        .nicht_verfuegbar => |g| return .{ .nicht_verfuegbar = g },
        .fehler => |f| return .{ .fehler = f },
    };
    const aus = fba.allocator().alloc(Status, l.auftraege.len) catch return .{ .fehler = "Puffer zu klein" };
    for (l.auftraege, aus) |s, *z| z.* = .{ .nr = s.nr, .rechner = s.rechner, .stand = standVon(s.stand), .zustand = s.zustand, .start = s.start, .ausgabe = s.ausgabe, .ergebnis = s.ergebnis };
    return .{ .ok = aus };
}

/// Neue Ausgabe und, wenn fertig, das Ergebnis nach $HOME/auslagern/<nr>/ holen. Fertig
/// abgeholt ist der Auftrag danach weg (status kennt ihn nicht mehr).
pub fn abholen(nr: []const u8, speicher: []u8, opt: Optionen) Antwort(Abholung) {
    if (!nrGueltig(nr)) return .{ .fehler = "Nummer ungültig" };
    const text = switch (anfrage(&.{ "RECHNEN_ABHOLEN ", nr }, null, speicher, opt)) {
        .ok => |t| t,
        .nicht_verfuegbar => |g| return .{ .nicht_verfuegbar = g },
        .fehler => |f| return .{ .fehler = f },
    };
    const A = struct {
        nr: []const u8 = "",
        fertig: bool = false,
        stand: []const u8 = "",
        zustand: []const u8 = "",
        code: ?i32 = null,
        signal: ?i32 = null,
        grund: []const u8 = "",
        ordner: []const u8 = "",
        ausgabe_neu: u64 = 0,
        fehler_neu: u64 = 0,
        dateien: u32 = 0,
    };
    return switch (lesen(A, text, nach(speicher, text))) {
        .ok => |a| .{ .ok = .{ .nr = a.nr, .fertig = a.fertig, .stand = standVon(a.stand), .zustand = a.zustand, .code = a.code, .signal = a.signal, .grund = a.grund, .ordner = a.ordner, .ausgabe_neu = a.ausgabe_neu, .fehler_neu = a.fehler_neu, .dateien = a.dateien } },
        .nicht_verfuegbar => |g| .{ .nicht_verfuegbar = g },
        .fehler => |f| .{ .fehler = f },
    };
}

/// Auftrag abbrechen (drüben beendet; danach abholen liefert „abgebrochen“ und das Teilergebnis)
pub fn abbrechen(nr: []const u8, speicher: []u8, opt: Optionen) Antwort(void) {
    if (!nrGueltig(nr)) return .{ .fehler = "Nummer ungültig" };
    return switch (anfrage(&.{ "RECHNEN_ABBRECHEN ", nr }, null, speicher, opt)) {
        .ok => .{ .ok = {} },
        .nicht_verfuegbar => |g| .{ .nicht_verfuegbar = g },
        .fehler => |f| .{ .fehler = f },
    };
}

// ---------------------------------------------------------------------------
// Innen
// ---------------------------------------------------------------------------

pub fn nrGueltig(t: []const u8) bool {
    // h + 5 Ziffern + - + 4 Hex
    if (t.len != 11 or t[0] != 'h' or t[6] != '-') return false;
    for (t[1..6]) |c| if (c < '0' or c > '9') return false;
    for (t[7..]) |c| if (!((c >= '0' and c <= '9') or (c >= 'a' and c <= 'f'))) return false;
    return true;
}

/// Der Teil von speicher hinter text (text liegt in speicher)
fn nach(speicher: []u8, text: []const u8) []u8 {
    const ende = @intFromPtr(text.ptr) + text.len - @intFromPtr(speicher.ptr);
    return speicher[@min(ende + 1, speicher.len)..];
}

fn standVon(t: []const u8) Stand {
    return std.meta.stringToEnum(Stand, t) orelse .unbekannt;
}

/// JSON der Antwort in T lesen; Texte zeigen in `text` oder in `rest`
fn lesen(comptime T: type, text: []const u8, rest: []u8) Antwort(T) {
    var fba = std.heap.FixedBufferAllocator.init(rest);
    return lesenMit(T, text, &fba);
}

fn lesenMit(comptime T: type, text: []const u8, fba: *std.heap.FixedBufferAllocator) Antwort(T) {
    const wert = std.json.parseFromSliceLeaky(T, fba.allocator(), text, .{ .ignore_unknown_fields = true, .allocate = .alloc_if_needed }) catch |e| return switch (e) {
        error.OutOfMemory => .{ .fehler = "Puffer zu klein" },
        else => .{ .fehler = "Antwort unlesbar" },
    };
    return .{ .ok = wert };
}

/// Eine Anfrage: Zeile aus `teile` (+ JSON von `json`, falls nicht null) an den Dienst, eine
/// Antwortzeile zurück. ok: das JSON hinter „OK “ (liegt am Anfang von `speicher`).
fn anfrage(teile: []const []const u8, json: anytype, speicher: []u8, opt: Optionen) Antwort([]const u8) {
    // Zeile bauen (in speicher; danach wird er für die Antwort wiederverwendet)
    var w: std.Io.Writer = .fixed(speicher);
    for (teile) |t| w.writeAll(t) catch return .{ .fehler = "Puffer zu klein" };
    if (@TypeOf(json) != @TypeOf(null)) {
        std.json.Stringify.value(json, .{ .emit_null_optional_fields = false }, &w) catch return .{ .fehler = "Puffer zu klein" };
    }
    w.writeByte('\n') catch return .{ .fehler = "Puffer zu klein" };
    const zeile = w.buffered();
    if (zeile.len > 8192) return .{ .fehler = "Anfrage zu lang (höchstens 8 KB: weniger oder kürzere Pfade, Ordner statt Einzeldateien)" };
    if (std.mem.indexOfScalar(u8, zeile[0 .. zeile.len - 1], '\n') != null) return .{ .fehler = "Zeilenumbruch in der Anfrage" };

    if (opt.dienst.len >= 108) return .{ .fehler = "Pfad des Dienstes zu lang" };
    const s_roh = linux.socket(linux.AF.UNIX, linux.SOCK.STREAM | linux.SOCK.CLOEXEC, 0);
    if (linux.errno(s_roh) != .SUCCESS) return .{ .fehler = "socket" };
    const s: i32 = @intCast(s_roh);
    defer _ = linux.close(s);
    var adr = linux.sockaddr.un{ .family = linux.AF.UNIX, .path = @splat(0) };
    @memcpy(adr.path[0..opt.dienst.len], opt.dienst);
    while (true) {
        const r = linux.connect(s, @ptrCast(&adr), @sizeOf(linux.sockaddr.un));
        switch (linux.errno(r)) {
            .SUCCESS => break,
            .INTR => continue,
            else => return .{ .nicht_verfuegbar = "Dienst der Oberfläche nicht erreichbar (nur in der Sandbox einer Saalburg-App)" },
        }
    }
    if (opt.frist_s > 0) {
        const tv = linux.timeval{ .sec = @intCast(opt.frist_s), .usec = 0 };
        _ = linux.setsockopt(s, linux.SOL.SOCKET, linux.SO.RCVTIMEO, std.mem.asBytes(&tv), @sizeOf(linux.timeval));
    }
    var gesendet: usize = 0;
    while (gesendet < zeile.len) {
        const r = linux.sendto(s, zeile[gesendet..].ptr, zeile.len - gesendet, linux.MSG.NOSIGNAL, null, 0);
        switch (linux.errno(r)) {
            .SUCCESS => gesendet += r,
            .INTR => continue,
            else => return .{ .fehler = "Senden an den Dienst fehlgeschlagen" },
        }
    }
    // Antwort: eine Zeile (an den Anfang von speicher; die Anfrage ist verschickt)
    var n: usize = 0;
    while (std.mem.indexOfScalar(u8, speicher[0..n], '\n') == null) {
        if (n == speicher.len) return .{ .fehler = "Puffer zu klein" };
        const r = linux.read(s, speicher[n..].ptr, speicher.len - n);
        switch (linux.errno(r)) {
            .SUCCESS => {
                if (r == 0) break;
                n += r;
            },
            .INTR => continue,
            .AGAIN => return .{ .fehler = "keine Antwort in der Frist" },
            else => return .{ .fehler = "Lesen vom Dienst fehlgeschlagen" },
        }
    }
    const ende = std.mem.indexOfScalar(u8, speicher[0..n], '\n') orelse return .{ .fehler = "keine Antwort" };
    return antwortLesen(speicher[0..ende]);
}

/// „OK <json>“ / „NICHT_VERFUEGBAR <Grund>“ / „FEHLER <Grund>“
fn antwortLesen(z: []const u8) Antwort([]const u8) {
    if (std.mem.startsWith(u8, z, "OK")) {
        const j = std.mem.trim(u8, z[2..], " ");
        return .{ .ok = if (j.len == 0) "{}" else j };
    }
    if (std.mem.startsWith(u8, z, "NICHT_VERFUEGBAR")) return .{ .nicht_verfuegbar = std.mem.trim(u8, z[16..], " ") };
    if (std.mem.startsWith(u8, z, "FEHLER")) return .{ .fehler = std.mem.trim(u8, z[6..], " ") };
    // Ältere Saalburg-Versionen kennen RECHNEN_* nicht („FEHLER unbekannter Befehl“, oben)
    return .{ .fehler = "unerwartete Antwort" };
}

// ---------------------------------------------------------------------------
// Tests: mit einer Attrappe des Dienstes (Unix-Socket in /tmp, ein Thread)
// ---------------------------------------------------------------------------

const Attrappe = struct {
    pfad: [64]u8 = @splat(0),
    fd: i32 = -1,
    /// je Verbindung: erhaltene Zeile, gesendete Antwort
    erhalten: [8][1024]u8 = undefined,
    erhalten_n: [8]usize = @splat(0),
    antworten: []const []const u8 = &.{},

    fn starten(a: *Attrappe) !void {
        const p = try std.fmt.bufPrint(&a.pfad, "/tmp/saalburg-rechnen-test-{d}.sock", .{linux.getpid()});
        a.pfad[p.len] = 0;
        _ = linux.unlink(@ptrCast(&a.pfad));
        a.fd = @intCast(linux.socket(linux.AF.UNIX, linux.SOCK.STREAM | linux.SOCK.CLOEXEC, 0));
        var adr = linux.sockaddr.un{ .family = linux.AF.UNIX, .path = @splat(0) };
        @memcpy(adr.path[0..p.len], p);
        if (linux.errno(linux.bind(a.fd, @ptrCast(&adr), @sizeOf(linux.sockaddr.un))) != .SUCCESS) return error.Bind;
        if (linux.errno(linux.listen(a.fd, 8)) != .SUCCESS) return error.Listen;
    }

    fn laufen(a: *Attrappe) void {
        for (a.antworten, 0..) |antw, i| {
            const c_roh = linux.accept4(a.fd, null, null, linux.SOCK.CLOEXEC);
            if (linux.errno(c_roh) != .SUCCESS) return;
            const c: i32 = @intCast(c_roh);
            var n: usize = 0;
            while (std.mem.indexOfScalar(u8, a.erhalten[i][0..n], '\n') == null and n < a.erhalten[i].len) {
                const r = linux.read(c, a.erhalten[i][n..].ptr, a.erhalten[i].len - n);
                if (linux.errno(r) != .SUCCESS or r == 0) break;
                n += r;
            }
            a.erhalten_n[i] = n;
            _ = linux.write(c, antw.ptr, antw.len);
            _ = linux.close(c);
        }
    }

    fn pfadText(a: *const Attrappe) []const u8 {
        return std.mem.sliceTo(&a.pfad, 0);
    }

    fn zeile(a: *const Attrappe, i: usize) []const u8 {
        return a.erhalten[i][0..a.erhalten_n[i]];
    }

    fn ende(a: *Attrappe) void {
        _ = linux.close(a.fd);
        _ = linux.unlink(@ptrCast(&a.pfad));
    }
};

test "Nummer" {
    try std.testing.expect(nrGueltig("h12345-0a9f"));
    try std.testing.expect(!nrGueltig("h12345-0A9F"));
    try std.testing.expect(!nrGueltig("h1234-0a9f"));
    try std.testing.expect(!nrGueltig("../../etc"));
    const nr = Nr.von("h00001-beef").?;
    try std.testing.expectEqualStrings("h00001-beef", nr.text());
}

test "Antwortzeilen" {
    try std.testing.expectEqualStrings("{\"a\":1}", antwortLesen("OK {\"a\":1}").ok);
    try std.testing.expectEqualStrings("kein Rechner gekoppelt", antwortLesen("NICHT_VERFUEGBAR kein Rechner gekoppelt").nicht_verfuegbar);
    try std.testing.expectEqualStrings("Datei nicht erlaubt", antwortLesen("FEHLER Datei nicht erlaubt").fehler);
    try std.testing.expect(antwortLesen("ABBRUCH") == .fehler);
}

test "mit Attrappe des Dienstes: rechner, starten, status, abholen, abbrechen" {
    const tt = std.testing;
    var a = Attrappe{ .antworten = &.{
        "OK {\"version\":\"202612041014\",\"schnittstelle\":1,\"name\":\"hier\",\"rechner\":[{\"name\":\"rechner-b\",\"erreichbar\":false,\"annehmen\":false,\"grund\":\"nicht erreichbar\"},{\"name\":\"rechner-a\",\"erreichbar\":true,\"annehmen\":true,\"version\":\"202612041014\",\"fraese\":false,\"nutzung\":false,\"laufend\":0,\"warteschlange\":0,\"kerne_rechner\":16,\"ram_rechner_mb\":32000,\"grenzen\":{\"ram_mb\":8192,\"kerne\":7,\"dauer_min\":60,\"platz_mb\":2048,\"gleichzeitig\":1,\"hoch\":false},\"neu\":\"unbekanntes Feld\"}]}\n",
        "OK {\"nr\":\"h12345-abcd\",\"eingabe_bytes\":4096,\"dateien\":2}\n",
        "OK {\"auftraege\":[{\"nr\":\"h12345-abcd\",\"rechner\":\"rechner-a\",\"stand\":\"wartet\",\"zustand\":\"wartet (Platz 1: belegt)\",\"start\":1764800000,\"ausgabe\":0,\"ergebnis\":0,\"gelesen\":0}]}\n",
        "OK {\"nr\":\"h12345-abcd\",\"fertig\":true,\"ordner\":\"/daten/appdaten/x/auslagern/h12345-abcd\",\"ausgabe_neu\":12,\"fehler_neu\":0,\"code\":0,\"signal\":null,\"grund\":\"\",\"dateien\":1,\"stand\":\"fertig\",\"zustand\":\"fertig (R\\u00fcckgabewert 0)\"}\n",
        "NICHT_VERFUEGBAR Rechnen auf gekoppelten Rechnern ist für diese App aus\n",
        "FEHLER /etc/passwd: nur Dateien aus dem App-Paket oder dem Datenordner\n",
    } };
    try a.starten();
    defer a.ende();
    const th = try std.Thread.spawn(.{}, Attrappe.laufen, .{&a});
    defer th.join();
    const opt = Optionen{ .dienst = a.pfadText(), .frist_s = 10 };
    var speicher: [16 * 1024]u8 = undefined;

    const l = rechner(&speicher, opt).ok;
    try tt.expectEqual(@as(usize, 2), l.rechner.len);
    try tt.expectEqualStrings("rechner-a", l.erster().?.name);
    try tt.expectEqual(@as(u32, 7), l.erster().?.grenzen.kerne);
    try tt.expect(!l.rechner[0].verfuegbar());
    try tt.expectEqualStrings("RECHNEN_RECHNER\n", a.zeile(0));

    const g = starten(.{ .programm = "bin/mandel", .args = &.{ "kachel", "0", "a\"b" }, .dateien = &.{"daten/"}, .kerne = 4 }, &speicher, opt).ok;
    try tt.expectEqualStrings("h12345-abcd", g.nr.text());
    try tt.expectEqualStrings("RECHNEN_STARTEN {\"programm\":\"bin/mandel\",\"args\":[\"kachel\",\"0\",\"a\\\"b\"],\"dateien\":[\"daten/\"],\"rechner\":\"\",\"prio\":\"niedrig\",\"kerne\":4}\n", a.zeile(1));

    const st = status(g.nr.text(), &speicher, opt).ok;
    try tt.expectEqual(@as(usize, 1), st.len);
    try tt.expectEqual(Stand.wartet, st[0].stand);
    try tt.expectEqualStrings("RECHNEN_STATUS h12345-abcd\n", a.zeile(2));

    const ab = abholen(g.nr.text(), &speicher, opt).ok;
    try tt.expect(ab.fertig and ab.code.? == 0 and ab.signal == null and ab.stand == .fertig);
    try tt.expectEqualStrings("fertig (Rückgabewert 0)", ab.zustand);
    try tt.expectEqualStrings("/daten/appdaten/x/auslagern/h12345-abcd", ab.ordner);

    try tt.expect(std.mem.indexOf(u8, abbrechen(g.nr.text(), &speicher, opt).nicht_verfuegbar, "aus") != null);
    try tt.expect(std.mem.indexOf(u8, starten(.{ .programm = "x", .dateien = &.{"/etc/passwd"} }, &speicher, opt).fehler, "nur Dateien") != null);
    try tt.expectEqualStrings("RECHNEN_ABBRECHEN h12345-abcd\n", a.zeile(4));
}

test "ohne Dienst: nicht verfügbar; Puffer zu klein; ungültige Nummer" {
    var speicher: [64]u8 = undefined;
    try std.testing.expect(rechner(&speicher, .{ .dienst = "/tmp/gibt-es-nicht-saalburg.sock" }) == .nicht_verfuegbar);
    try std.testing.expectEqualStrings("Puffer zu klein", starten(.{ .programm = "p" ** 80 }, &speicher, .{}).fehler);
    try std.testing.expectEqualStrings("Nummer ungültig", abholen("../x", &speicher, .{}).fehler);
}
