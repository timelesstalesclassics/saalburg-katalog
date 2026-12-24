//! Welche Zig-Fassung? Beide liegen als unveränderte Archive von ziglang.org entpackt im Paket.
//!
//! Ein Projekt legt seine Fassung mit einer Datei „.zig-version“ fest (eine Zeile, z. B. 0.16.0
//! oder 0.16). Sie gilt für ihren Ordner und alle darunter. Ohne Datei gilt der Standard.

const std = @import("std");
const sys = @import("sys.zig");
const Text = sys.Text;

pub const DATEI = ".zig-version";

pub const Fassung = struct {
    name: Text,
    kurz: Text,
    /// Ordner im Paket. „zig“ bleibt 0.16.0: Apps mit `werkzeuge = zig >=1.1` rufen
    /// $SAALBURG_WERKZEUG_ZIG/zig/zig auf und sollen denselben Compiler behalten.
    ordner: Text,
};

pub const ALLE = [_]Fassung{
    .{ .name = "0.17.1", .kurz = "0.17", .ordner = "zig-0.17" },
    .{ .name = "0.16.0", .kurz = "0.16", .ordner = "zig" },
};
pub const STANDARD = &ALLE[0];

pub fn suchen(name: Text) ?*const Fassung {
    for (&ALLE) |*f| {
        if (std.mem.eql(u8, name, f.name) or std.mem.eql(u8, name, f.kurz)) return f;
    }
    return null;
}

pub fn programm(a: sys.Allocator, f: *const Fassung) !Text {
    return std.fmt.allocPrint(a, "{s}/{s}/zig", .{ try sys.paket(a), f.ordner });
}

pub const Wahl = union(enum) {
    standard,
    /// Festgelegt in dieser Datei
    datei: struct { fassung: *const Fassung, pfad: Text },
    /// Die Datei nennt eine Fassung, die es hier nicht gibt
    unbekannt: struct { wert: Text, pfad: Text },
};

/// Sucht .zig-version von ordner aufwärts bis einschließlich oben (oder bis zur Wurzel)
pub fn fuerOrdner(a: sys.Allocator, ordner: Text, oben: Text) !Wahl {
    var o: Text = ordner;
    while (true) {
        const pfad = try sys.verbinden(a, o, DATEI);
        if (try sys.istDatei(a, pfad)) {
            if (try sys.lesen(a, pfad, 256)) |inhalt| {
                const wert = ersteZeile(inhalt);
                if (wert.len > 0) {
                    if (suchen(wert)) |f| return .{ .datei = .{ .fassung = f, .pfad = pfad } };
                    return .{ .unbekannt = .{ .wert = try sys.sauber(a, wert[0..@min(wert.len, 40)]), .pfad = pfad } };
                }
            }
        }
        if (std.mem.eql(u8, o, oben)) return .standard;
        o = std.fs.path.dirname(o) orelse return .standard;
    }
}

/// Erste Zeile mit Inhalt; „#“ beginnt einen Kommentar
fn ersteZeile(inhalt: Text) Text {
    var it = std.mem.splitScalar(u8, inhalt, '\n');
    while (it.next()) |z| {
        const t = std.mem.trim(u8, z[0 .. std.mem.indexOfScalar(u8, z, '#') orelse z.len], sys.RAND);
        if (t.len > 0) return t;
    }
    return "";
}

test "Fassung nach Name und erste Zeile" {
    try std.testing.expectEqualStrings("0.16.0", suchen("0.16").?.name);
    try std.testing.expectEqualStrings("0.17.1", suchen("0.17.1").?.name);
    try std.testing.expect(suchen("0.1") == null);
    try std.testing.expectEqualStrings("0.16", ersteZeile("# Projekt\n\n 0.16 # fest\r\n0.17\n"));
}
