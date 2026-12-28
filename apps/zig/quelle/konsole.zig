//! Terminal der App: Begrüßung, dann eine Shell in den Dokumenten mit zig im PATH.
//! Farben für Text und Akzent kommen aus Saalburgs Aussehen (PLATTFORM.md, Abschnitt 5); der
//! Hintergrund des Terminals bleibt unverändert.

const std = @import("std");
const sys = @import("sys.zig");
const fassung = @import("fassung.zig");
const Text = sys.Text;

const AUSSEHEN = [_]Text{ "/daten/system/aussehen/saalburg.conf", "/usr/lib/osproto/aussehen/saalburg.conf" };
const AUS = "\x1b[0m";
const FETT = "\x1b[1m";

const Farben = struct {
    text: u24 = 0xc0caf5,
    text_hell: u24 = 0xf2f4fb,
    text_gedaempft: u24 = 0x8089b0,
    akzent: u24 = 0x7aa2f7,
    fehler: u24 = 0xf7768e,

    fn lesen(inhalt: Text) Farben {
        var f: Farben = .{};
        var it = std.mem.splitScalar(u8, inhalt, '\n');
        while (it.next()) |zeile| {
            if (std.mem.startsWith(u8, std.mem.trim(u8, zeile, sys.RAND), "#")) continue;
            const gleich = std.mem.indexOfScalar(u8, zeile, '=') orelse continue;
            const name = std.mem.trim(u8, zeile[0..gleich], sys.RAND);
            const w = std.mem.trim(u8, zeile[gleich + 1 ..], sys.RAND);
            if (w.len != 7 or w[0] != '#') continue;
            const zahl = std.fmt.parseInt(u24, w[1..], 16) catch continue;
            inline for (.{ "text", "text_hell", "text_gedaempft", "akzent", "fehler" }) |feld| {
                if (std.mem.eql(u8, name, feld)) @field(f, feld) = zahl;
            }
        }
        return f;
    }
};

fn farbe(a: sys.Allocator, w: u24) !Text {
    return std.fmt.allocPrint(a, "\x1b[38;2;{d};{d};{d}m", .{ w >> 16, (w >> 8) & 0xff, w & 0xff });
}

pub fn starten(a: sys.Allocator, umgebung: sys.Umgebung) !u8 {
    var werte: Farben = .{};
    for (AUSSEHEN) |p| {
        werte = .lesen(try sys.lesen(a, p, 64 * 1024) orelse continue);
        break;
    }
    const text = try farbe(a, werte.text);
    const hell = try farbe(a, werte.text_hell);
    const grau = try farbe(a, werte.text_gedaempft);
    const akzent = try farbe(a, werte.akzent);
    const rot = try farbe(a, werte.fehler);
    const paket = try sys.paket(a);

    for (&fassung.ALLE) |*f| {
        const p = try fassung.programm(a, f);
        if (try sys.startbar(a, p)) continue;
        _ = sys.schreiben(1, try std.fmt.allocPrint(a, "{s}Zig {s} fehlt im Paket ({s}) – App bitte neu installieren.{s}\nEnter beendet.", .{ rot, f.name, p, AUS }));
        var b: [1]u8 = undefined;
        _ = sys.linux.read(0, &b, 1);
        return 1;
    }
    const cache = try umgebung.cache(a);
    try @import("werkzeuge.zig").alteFassungWeg(a, cache);
    const dokumente = try sys.verbinden(a, umgebung.home(), "Dokumente");
    try sys.ordnerAnlegen(a, dokumente, 0o700);

    _ = sys.schreiben(1, try std.fmt.allocPrint(a,
        \\{[hell]s}{[fett]s}Zig {[standard]s}{[aus]s} {[grau]s}– Compiler und Build-System für Saalburg, dazu Zig {[andere]s}{[aus]s}
        \\
        \\{[text]s}Arbeitsordner: {[akzent]s}~/Dokumente{[text]s} (Projekte bringt die Dateien-App oder Claude hierher)
        \\
        \\  {[akzent]s}zig init{[grau]s}                neues Projekt im aktuellen Ordner
        \\  {[akzent]s}zig build{[grau]s}               bauen (Ergebnis in zig-out/)
        \\  {[akzent]s}zig build run{[grau]s}           bauen und starten
        \\  {[akzent]s}zig build test{[grau]s}          Tests
        \\  {[akzent]s}zig fmt .{[grau]s}               formatieren
        \\
        \\  {[akzent]s}zig-0.16{[grau]s} / {[akzent]s}zig-0.17{[grau]s}     genau diese Fassung
        \\  {[akzent]s}echo 0.16.0 > .zig-version{[grau]s}   Fassung für diesen Ordner festlegen
        \\
        \\{[text]s}Der erste Aufruf von zig init oder zig build dauert deutlich länger (Zig übersetzt sein Build-System).
        \\Für Saalburg-Apps: {[akzent]s}-Dtarget=x86_64-linux-musl -Dcpu=x86_64_v2{[text]s}
        \\Claude baut über die Verbindung der App (Einstellungen → Steuerung durch Claude).
        \\Kein Internet: Abhängigkeiten als .path ins Projekt legen.  {[grau]s}exit beendet.{[aus]s}
        \\
        \\
    , .{ .hell = hell, .fett = FETT, .aus = AUS, .grau = grau, .text = text, .akzent = akzent, .standard = fassung.STANDARD.name, .andere = fassung.ALLE[1].name }));

    const rc = try std.fmt.allocPrint(a, "{s}/werkzeug/bashrc", .{paket});
    const pfad = try std.fmt.allocPrint(a, "{s}/befehle:{s}", .{ paket, umgebung.wert("PATH") orelse "/usr/bin:/bin" });
    const verlauf = umgebung.wert("HISTFILE") orelse try sys.verbinden(a, umgebung.home(), ".bash_history");
    const env = try umgebung.mit(a, &.{ .{ "PATH", pfad }, .{ "ZIG_AKZENT", akzent }, .{ "ZIG_AUS", AUS }, .{ "HISTFILE", verlauf } });
    const env_sh = try umgebung.mit(a, &.{ .{ "PATH", pfad }, .{ "ZIG_AKZENT", akzent }, .{ "ZIG_AUS", AUS }, .{ "HISTFILE", verlauf }, .{ "ENV", rc } });
    _ = sys.linux.chdir(try a.dupeSentinel(u8, dokumente, 0));
    _ = sys.linux.execve("/bin/bash", try sys.argumente(a, &.{ "bash", "--rcfile", rc, "-i" }), env);
    _ = sys.linux.execve("/bin/sh", try sys.argumente(a, &.{ "sh", "-i" }), env_sh);
    _ = sys.schreiben(1, "keine Shell gefunden\n");
    return 1;
}

test "Farben aus saalburg.conf" {
    const f: Farben = .lesen("# text = #000000\ntext = #010203\nakzent=#ffffff\nfehler = rot\n");
    try std.testing.expectEqual(@as(u24, 0x010203), f.text);
    try std.testing.expectEqual(@as(u24, 0xffffff), f.akzent);
    try std.testing.expectEqual(@as(u24, 0xf7768e), f.fehler);
}
