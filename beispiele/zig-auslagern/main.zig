//! Beispiel „Zig Auslagern“ (Zig 0.16): ein Mandelbrot-Bild in Kacheln rechnen – auf einem
//! gekoppelten Saalburg-Rechner (Recht „auslagern“, PLATTFORM.md Abschnitt 20) oder selbst.
//!
//!   zig-auslagern                          App (Terminal): Kacheln verteilen, Bild nach
//!                                          ~/Dokumente/mandelbrot.pgm
//!   zig-auslagern kachel <y0> <y1> <b> <h> Rechenprogramm: Zeilen y0..y1-1 eines b×h-Bildes
//!                                          → kachel.raw im Arbeitsordner (1 Byte je Bildpunkt)
//!
//! Dasselbe statische Programm ist App und Rechenprogramm: Saalburg schickt es mit
//! (`programm = "zig-auslagern"`, relativ zum Paket) und startet es drüben im Arbeitsordner.
//! Jede Kachel ist ein eigener Auftrag; ein Ziel mit „gleichzeitig 1“ arbeitet sie
//! nacheinander ab (Warteschlange). Was nicht ausgelagert werden kann, rechnet die App selbst.
//! Bauen: ./bauen.sh

const std = @import("std");
const linux = std.os.linux;
const rechnen = @import("saalburg_rechnen");

const BREITE = 3200;
const HOEHE = 2400;
const KACHELN = 4;
const ITER = 4000;

pub fn main(init: std.process.Init) !void {
    const args = try init.minimal.args.toSlice(init.arena.allocator());
    const kerne = kerneVon(init.environ_map.get("SAALBURG_KERNE"));
    if (args.len >= 6 and std.mem.eql(u8, args[1], "kachel")) {
        const y0 = try std.fmt.parseInt(u32, args[2], 10);
        const y1 = try std.fmt.parseInt(u32, args[3], 10);
        const b = try std.fmt.parseInt(u32, args[4], 10);
        const h = try std.fmt.parseInt(u32, args[5], 10);
        if (y0 >= y1 or y1 > h or b == 0 or b > 20000 or h > 20000) return error.Angaben;
        const zeilen = try init.gpa.alloc(u8, @as(usize, y1 - y0) * b);
        defer init.gpa.free(zeilen);
        try rechneParallel(zeilen, y0, y1, b, h, kerne);
        try schreiben("kachel.raw", zeilen);
        sagen("kachel {d}–{d} fertig ({d} Kern(e))\n", .{ y0, y1, kerne });
        return;
    }
    const heim = init.environ_map.get("HOME") orelse return error.KeinHome;
    try app(init.gpa, heim, kerne);
}

const Kachel = struct {
    y0: u32,
    y1: u32,
    nr: ?rechnen.Nr = null,
    fertig: bool = false,
};

fn app(gpa: std.mem.Allocator, heim: []const u8, kerne: u32) !void {
    const bild = try gpa.alloc(u8, BREITE * HOEHE);
    defer gpa.free(bild);
    var kacheln: [KACHELN]Kachel = undefined;
    for (&kacheln, 0..) |*k, i| k.* = .{ .y0 = @intCast(i * HOEHE / KACHELN), .y1 = @intCast((i + 1) * HOEHE / KACHELN) };

    // Puffer für die Bibliothek: keine Allokation dort, alles zeigt hier hinein
    var speicher: [16 * 1024]u8 = undefined;
    var auslagern = false;
    switch (rechnen.rechner(&speicher, .{})) {
        .ok => |l| if (l.erster()) |r| {
            sagen("Rechne auf „{s}“ (Saalburg {s}, bis {d} Kern(e), {d} MB je Auftrag)\n", .{ r.name, r.version, r.grenzen.kerne, r.grenzen.ram_mb });
            auslagern = true;
        } else sagen("Kein gekoppelter Rechner nimmt gerade an – rechne selbst.\n", .{}),
        .nicht_verfuegbar => |grund| sagen("Auslagern nicht verfügbar ({s}) – rechne selbst.\n", .{grund}),
        .fehler => |f| sagen("Auslagern: {s} – rechne selbst.\n", .{f}),
    }

    // Kacheln übergeben (jede ein eigener Auftrag); was nicht geht, gleich selbst rechnen
    for (&kacheln) |*k| {
        if (auslagern) {
            var zb: [4][12]u8 = undefined;
            const a = [_][]const u8{
                "kachel",
                try std.fmt.bufPrint(&zb[0], "{d}", .{k.y0}),
                try std.fmt.bufPrint(&zb[1], "{d}", .{k.y1}),
                try std.fmt.bufPrint(&zb[2], "{d}", .{BREITE}),
                try std.fmt.bufPrint(&zb[3], "{d}", .{HOEHE}),
            };
            switch (rechnen.starten(.{ .programm = "zig-auslagern", .args = &a }, &speicher, .{})) {
                .ok => |g| {
                    k.nr = g.nr;
                    sagen("Kachel {d}–{d}: Auftrag {s}\n", .{ k.y0, k.y1, g.nr.text() });
                    continue;
                },
                .nicht_verfuegbar => |grund| sagen("Kachel {d}–{d}: nicht verfügbar ({s})\n", .{ k.y0, k.y1, grund }),
                .fehler => |f| sagen("Kachel {d}–{d}: {s}\n", .{ k.y0, k.y1, f }),
            }
        }
        try rechneParallel(bild[k.y0 * BREITE .. k.y1 * BREITE], k.y0, k.y1, BREITE, HOEHE, kerne);
        k.fertig = true;
        sagen("Kachel {d}–{d}: selbst gerechnet\n", .{ k.y0, k.y1 });
    }

    // Ausgelagerte Kacheln abholen (alle 2 s); Ergebnis: ~/auslagern/<nr>/ergebnis/kachel.raw
    var offen: usize = 0;
    for (kacheln) |k| offen += @intFromBool(!k.fertig);
    while (offen > 0) {
        schlafen(2000);
        for (&kacheln) |*k| {
            if (k.fertig) continue;
            const nr = k.nr.?;
            switch (rechnen.abholen(nr.text(), &speicher, .{})) {
                .ok => |ab| {
                    if (!ab.fertig) continue;
                    k.fertig = true;
                    offen -= 1;
                    var pb: [256]u8 = undefined;
                    const pfad = try std.fmt.bufPrintZ(&pb, "{s}/ergebnis/kachel.raw", .{ab.ordner});
                    const ziel = bild[k.y0 * BREITE .. k.y1 * BREITE];
                    if (ab.code == 0 and lesen(pfad, ziel)) {
                        sagen("Kachel {d}–{d}: zurück ({s})\n", .{ k.y0, k.y1, ab.zustand });
                    } else {
                        sagen("Kachel {d}–{d}: {s} {s} – rechne selbst\n", .{ k.y0, k.y1, ab.zustand, ab.grund });
                        try rechneParallel(ziel, k.y0, k.y1, BREITE, HOEHE, kerne);
                    }
                },
                .nicht_verfuegbar, .fehler => |t| {
                    sagen("Kachel {d}–{d}: {s} – rechne selbst\n", .{ k.y0, k.y1, t });
                    k.fertig = true;
                    offen -= 1;
                    try rechneParallel(bild[k.y0 * BREITE .. k.y1 * BREITE], k.y0, k.y1, BREITE, HOEHE, kerne);
                },
            }
        }
    }

    // Bild als PGM in die Dokumente (teilbar über den Dateidienst)
    var pb: [256]u8 = undefined;
    const ziel = try std.fmt.bufPrintZ(&pb, "{s}/Dokumente/mandelbrot.pgm", .{heim});
    var kopf: [32]u8 = undefined;
    const k = try std.fmt.bufPrint(&kopf, "P5\n{d} {d}\n255\n", .{ BREITE, HOEHE });
    const fd = try oeffnen(ziel);
    defer _ = linux.close(fd);
    try alles(fd, k);
    try alles(fd, bild);
    sagen("Fertig: {s}\n", .{ziel});
    // Terminal-App: offen lassen, bis der Nutzer sie schließt
    while (true) schlafen(60_000);
}

// --- Rechnen ---------------------------------------------------------------------------------

fn kerneVon(env: ?[]const u8) u32 {
    if (env) |t| {
        const n = std.fmt.parseInt(u32, t, 10) catch 0;
        if (n > 0) return @min(n, 256);
    }
    const n = std.Thread.getCpuCount() catch 1;
    return @intCast(@max(1, @min(n, 256)));
}

fn zeile(aus: []u8, y: u32, b: u32, h: u32) void {
    const ci = -1.2 + 2.4 * @as(f64, @floatFromInt(y)) / @as(f64, @floatFromInt(h));
    for (aus, 0..) |*p, x| {
        const cr = -2.2 + 3.2 * @as(f64, @floatFromInt(x)) / @as(f64, @floatFromInt(b));
        var zr: f64 = 0;
        var zi: f64 = 0;
        var n: u32 = 0;
        while (n < ITER and zr * zr + zi * zi < 4) : (n += 1) {
            const t = zr * zr - zi * zi + cr;
            zi = 2 * zr * zi + ci;
            zr = t;
        }
        p.* = if (n == ITER) 0 else @intCast(255 - @min(255, n * 255 / 60));
    }
}

fn streifen(aus: []u8, y0: u32, schritt: u32, start: u32, y1: u32, b: u32, h: u32) void {
    var y = y0 + start;
    while (y < y1) : (y += schritt) zeile(aus[(y - y0) * b ..][0..b], y, b, h);
}

/// Zeilen y0..y1 mit bis zu `kerne` Threads (jede k-te Zeile je Thread: gleich verteilt)
fn rechneParallel(aus: []u8, y0: u32, y1: u32, b: u32, h: u32, kerne: u32) !void {
    var threads: [64]std.Thread = undefined;
    const n: u32 = @min(kerne, threads.len);
    for (1..n) |i| threads[i] = try std.Thread.spawn(.{}, streifen, .{ aus, y0, n, @as(u32, @intCast(i)), y1, b, h });
    streifen(aus, y0, n, 0, y1, b, h);
    for (1..n) |i| threads[i].join();
}

// --- Dateien und Ausgabe (nur Systemaufrufe) ------------------------------------------------

fn sagen(comptime fmt: []const u8, args: anytype) void {
    var b: [512]u8 = undefined;
    const t = std.fmt.bufPrint(&b, fmt, args) catch return;
    alles(1, t) catch {};
}

fn schlafen(ms: u64) void {
    const ts = linux.timespec{ .sec = @intCast(ms / 1000), .nsec = @intCast((ms % 1000) * 1_000_000) };
    _ = linux.nanosleep(&ts, null);
}

fn oeffnen(pfad: [*:0]const u8) !i32 {
    const r = linux.open(pfad, .{ .ACCMODE = .WRONLY, .CREAT = true, .TRUNC = true, .CLOEXEC = true }, 0o644);
    if (linux.errno(r) != .SUCCESS) return error.Oeffnen;
    return @intCast(r);
}

fn alles(fd: i32, daten: []const u8) !void {
    var n: usize = 0;
    while (n < daten.len) {
        const r = linux.write(fd, daten[n..].ptr, daten.len - n);
        switch (linux.errno(r)) {
            .SUCCESS => n += r,
            .INTR => continue,
            else => return error.Schreiben,
        }
    }
}

fn schreiben(pfad: [*:0]const u8, daten: []const u8) !void {
    const fd = try oeffnen(pfad);
    defer _ = linux.close(fd);
    try alles(fd, daten);
}

/// Genau ziel.len Bytes lesen (false: fehlt oder falsche Größe)
fn lesen(pfad: [*:0]const u8, ziel: []u8) bool {
    const r = linux.open(pfad, .{ .ACCMODE = .RDONLY, .CLOEXEC = true }, 0);
    if (linux.errno(r) != .SUCCESS) return false;
    const fd: i32 = @intCast(r);
    defer _ = linux.close(fd);
    var n: usize = 0;
    while (n < ziel.len) {
        const g = linux.read(fd, ziel[n..].ptr, ziel.len - n);
        if (linux.errno(g) != .SUCCESS or g == 0) return false;
        n += g;
    }
    var rest: [1]u8 = undefined;
    return linux.read(fd, &rest, 1) == 0;
}

test "eine Zeile: Rand hell, Inneres schwarz" {
    var z: [64]u8 = undefined;
    zeile(&z, 32, 64, 64);
    try std.testing.expect(z[0] > 200);
    try std.testing.expectEqual(@as(u8, 0), z[44]);
}
