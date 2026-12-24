//! Werkzeuge für Claude: Zig-Projekte in den Dokumenten der App bauen, testen und starten.
//! Läuft in der Sandbox der App (ohne Netz); die laufende App (Terminal) wird nicht gebraucht.

const std = @import("std");
const sys = @import("sys.zig");
const mcp = @import("mcp.zig");
const fassung = @import("fassung.zig");
const Text = sys.Text;
const Allocator = sys.Allocator;
const Argumente = mcp.Argumente;
const Antwort = mcp.Antwort;
const Fehler = mcp.Fehler;
const fehler = mcp.fehler;

const ZEIT_STANDARD = 600;
const ZEIT_MAX = 3600;
/// Zeichen Ausgabe an Claude
const AUSGABE_MAX = 40_000;
const OPTIMIERUNG = [_]Text{ "Debug", "ReleaseSafe", "ReleaseFast", "ReleaseSmall" };
const SAALBURG_ZIEL = "x86_64-linux-musl";
const SAALBURG_CPU = "x86_64_v2";

const ANLEITUNG = std.fmt.comptimePrint(
    \\Zig {0s} (Standard) und {1s} auf Saalburg, in der Sandbox der App „zig“ (ohne Netz).
    \\Gearbeitet wird nur in den Dokumenten der App (Ort app.zig:/ im Dateidienst).
    \\
    \\Ablauf:
    \\1. Projekt hinbringen: `app datei kopieren claude:/<pfad>/<projekt> app.zig:/`
    \\   Der Dateidienst überschreibt nicht: gibt es app.zig:/<projekt> schon, vorher
    \\   `app datei loeschen app.zig:/<projekt>` (wandert in den Papierkorb der App).
    \\   Ohne Freigabe „Dokumente“ für Claude fragt Saalburg bei jedem Zugriff am Bildschirm.
    \\2. `zig_bauen` bzw. `zig_test` mit projekt="<projekt>" (Ordner mit build.zig oder eine .zig-Datei).
    \\   Für Saalburg-Apps ziel="saalburg" (= -target x86_64-linux-musl -mcpu x86_64_v2).
    \\   `zig_bauen` mit schritt="run" baut und startet; `programm_ausfuehren` startet Gebautes.
    \\3. Ergebnis zurückholen: `app datei kopieren app.zig:/<projekt>/zig-out claude:/<ziel>/`
    \\   (das Ausführbar-Bit geht beim Kopieren verloren: danach `chmod +x`).
    \\Zig-Fassung: Ein Projekt legt sie mit einer Datei .zig-version fest (eine Zeile, z. B. {1s};
    \\gilt auch für Unterordner). Die Angabe version="{1s}" geht vor, ohne beides gilt {0s}.
    \\Der erste Aufruf von init oder build mit {0s} dauert deutlich länger und zeigt dabei nichts an:
    \\Zig übersetzt dann einmal sein Build-System (ebenso nach cache_leeren mit alles=true). Nicht
    \\abbrechen, sonst beginnt es von vorn.
    \\Neues Projekt direkt hier: `zig` mit argumente=["init"], ordner="<name>".
    \\Abhängigkeiten mit url in build.zig.zon lädt Zig hier nicht (kein Netz): als .path-Abhängigkeit
    \\ins Projekt legen. Caches liegen außerhalb der Dokumente (cache_leeren gibt Platz frei).
    \\Jeder Befehl hat ein Zeitlimit (zeitlimit_s, Standard {2d} s, höchstens {3d} s).
, .{ fassung.ALLE[0].name, fassung.ALLE[1].name, ZEIT_STANDARD, ZEIT_MAX });

// Eigenschaften der Werkzeuge als JSON
const E_PROJEKT =
    \\"projekt": {"type": "string", "description": "Ordner mit build.zig oder .zig-Datei, relativ zu den Dokumenten der App (z. B. \"hallo\" oder \"hallo/main.zig\")"}
;
const E_ORDNER =
    \\"projekt": {"type": "string", "description": "Projektordner relativ zu den Dokumenten"}
;
const E_BAU =
    \\"optimierung": {"type": "string", "enum": ["Debug", "ReleaseSafe", "ReleaseFast", "ReleaseSmall"], "description": "Optimierung (-Doptimize bzw. -O)"},
    \\"ziel": {"type": "string", "description": "\"saalburg\" (x86_64-linux-musl, x86_64_v2: für Saalburg-Apps), \"nativ\" (Standard) oder ein Zig-Ziel wie \"x86_64-windows-gnu\""},
    \\"cpu": {"type": "string", "description": "CPU-Modell (-Dcpu bzw. -mcpu), z. B. \"x86_64_v3\"; überschreibt das von ziel"},
    \\"argumente": {"type": "array", "items": {"type": "string"}, "description": "weitere Argumente, unverändert an zig angehängt"}
;
const E_ZEIT = std.fmt.comptimePrint("\"zeitlimit_s\": {{\"type\": \"integer\", \"minimum\": 1, \"maximum\": {d}, \"description\": \"Sekunden bis zum Abbruch (Standard {d})\"}}", .{ ZEIT_MAX, ZEIT_STANDARD });
const E_VERSION = std.fmt.comptimePrint("\"version\": {{\"type\": \"string\", \"enum\": [\"{s}\", \"{s}\"], \"description\": \"Zig-Fassung; geht vor der Datei .zig-version des Projekts (ohne beides {s})\"}}", .{ fassung.ALLE[0].name, fassung.ALLE[1].name, fassung.STANDARD.name });

pub const WERKZEUGE = [_]mcp.Werkzeug{
    .{
        .name = "zig_version",
        .beschreibung = "Zig-Fassungen, Pfade, Ziel für Saalburg-Apps und Belegung der Caches.",
        .eigenschaften = "{" ++ E_VERSION ++ "}",
        .funktion = zigVersion,
    },
    .{
        .name = "projekte",
        .beschreibung = "Zeigt die Projekte in den Dokumenten der App (Ordner mit build.zig, .zig-Dateien, zig-out, festgelegte Zig-Fassung).",
        .funktion = projekte,
    },
    .{
        .name = "zig_bauen",
        .beschreibung = "Baut ein Zig-Projekt in den Dokumenten der App: Ordner mit build.zig → `zig build [schritt]`, " ++
            ".zig-Datei → `zig build-exe` nach zig-out/bin/. Gibt Ausgabe, Rückgabewert und die Dateien in zig-out zurück.",
        .eigenschaften = "{" ++ E_PROJEKT ++ ", \"schritt\": {\"type\": \"string\", \"description\": \"Build-Schritt bei build.zig (Standard install; z. B. run, test)\"}, " ++
            E_BAU ++ ", " ++ E_VERSION ++ ", " ++ E_ZEIT ++ "}",
        .pflicht = &.{"projekt"},
        .funktion = zigBauen,
    },
    .{
        .name = "zig_test",
        .beschreibung = "Testet ein Zig-Projekt: Ordner mit build.zig → `zig build test`, .zig-Datei → `zig test`. " ++
            "filter (nur bei Dateien) wählt Tests nach Namen.",
        .eigenschaften = "{" ++ E_PROJEKT ++ ", \"filter\": {\"type\": \"string\", \"description\": \"--test-filter (nur bei .zig-Dateien)\"}, " ++
            E_BAU ++ ", " ++ E_VERSION ++ ", " ++ E_ZEIT ++ "}",
        .pflicht = &.{"projekt"},
        .funktion = zigTest,
    },
    .{
        .name = "programm_ausfuehren",
        .beschreibung = "Startet ein gebautes Programm in der Sandbox der App (ohne Netz, ohne Fenster), mit Argumenten, " ++
            "Eingabe auf stdin und Zeitlimit. Arbeitsordner ist der Projektordner.",
        .eigenschaften = "{" ++ E_ORDNER ++
            \\, "programm": {"type": "string", "description": "Pfad relativ zum Projektordner (Standard: das einzige Programm in zig-out/bin)"},
            \\"argumente": {"type": "array", "items": {"type": "string"}, "description": "Argumente für das Programm"},
            \\"eingabe": {"type": "string", "description": "Text für stdin"},
        ++ E_ZEIT ++ "}",
        .pflicht = &.{"projekt"},
        .funktion = programmAusfuehren,
    },
    .{
        .name = "zig_fmt",
        .beschreibung = "Prüft die Formatierung (zig fmt --check) eines Projekts oder einer Datei; mit aendern=true wird formatiert.",
        .eigenschaften = "{" ++ E_PROJEKT ++ ", \"aendern\": {\"type\": \"boolean\", \"description\": \"Dateien formatieren statt nur prüfen\"}, " ++ E_VERSION ++ "}",
        .pflicht = &.{"projekt"},
        .funktion = zigFmt,
    },
    .{
        .name = "zig",
        .beschreibung = "Beliebiger zig-Befehl (z. B. [\"init\"], [\"build-lib\", …], [\"cc\", …], [\"translate-c\", …], [\"targets\"]) " ++
            "in einem Ordner der Dokumente. Bei [\"init\"] wird der Ordner angelegt, wenn es ihn nicht gibt.",
        .eigenschaften =
        \\{"argumente": {"type": "array", "items": {"type": "string"}, "minItems": 1, "description": "Argumente nach zig"},
        \\"ordner": {"type": "string", "description": "Arbeitsordner relativ zu den Dokumenten (Standard: Dokumente selbst)"},
        ++ E_VERSION ++ ", " ++ E_ZEIT ++ "}",
        .pflicht = &.{"argumente"},
        .funktion = zigBefehl,
    },
    .{
        .name = "cache_leeren",
        .beschreibung = "Löscht Zig-Caches (liegen außerhalb der Dokumente): den eines Projekts oder mit alles=true alle " ++
            "(Projekt-Caches und globaler Cache). Nächster Bau dauert dann länger.",
        .eigenschaften = "{" ++ E_ORDNER ++ ", \"alles\": {\"type\": \"boolean\"}}",
        .funktion = cacheLeeren,
    },
};

var umgebung: sys.Umgebung = undefined;

pub fn starten(u: sys.Umgebung) !u8 {
    umgebung = u;
    var arena: std.heap.ArenaAllocator = .init(std.heap.page_allocator);
    try alteFassungWeg(arena.allocator(), try u.cache(arena.allocator()));
    arena.deinit();
    std.debug.print("zig-MCP {s} gestartet\n", .{fassung.STANDARD.name});
    try mcp.laufen(&.{ .name = "zig", .version = fassung.STANDARD.name, .anleitung = ANLEITUNG, .werkzeuge = &WERKZEUGE });
    return 0;
}

/// Version 1.0 der App hatte Zig nach $XDG_CACHE_HOME/zig-werkzeug entpackt (~400 MB)
pub fn alteFassungWeg(a: Allocator, cache: Text) !void {
    try sys.loeschen(a, try sys.verbinden(a, cache, "zig-werkzeug"));
}

// ---------------------------------------------------------------------------
// Dokumente der App
// ---------------------------------------------------------------------------

fn dokumente(a: Allocator) !Text {
    const p = try sys.verbinden(a, umgebung.home(), "Dokumente");
    try sys.ordnerAnlegen(a, p, 0o700);
    return sys.echterPfad(a, p);
}

/// Pfad relativ zu den Dokumenten; nie außerhalb (auch nicht über Links), nie im Papierkorb
fn inDokumente(a: Allocator, angabe: Text, muss_existieren: bool) Fehler!Text {
    var rel = std.mem.trim(u8, angabe, sys.RAND);
    if (std.mem.indexOfScalar(u8, rel, 0) != null) return error.Nullzeichen;
    // Ort des Dateidienstes: app.zig:/projekt
    if (std.mem.startsWith(u8, rel, "app.")) {
        if (std.mem.indexOf(u8, rel, ":/")) |i| rel = rel[i + 2 ..];
    }
    rel = std.mem.trimStart(u8, rel, "/");
    const wurzel = try dokumente(a);
    const pfad = try sys.echterPfad(a, try sys.verbinden(a, wurzel, rel));
    if (!sys.liegtIn(pfad, wurzel)) return fehler(a, "„{s}“ liegt nicht in den Dokumenten der App", .{rel});
    var teile = std.mem.splitScalar(u8, pfad[wurzel.len..], '/');
    while (teile.next()) |t| {
        if (std.mem.eql(u8, t, ".Papierkorb")) return fehler(a, "im Papierkorb wird nicht gearbeitet", .{});
    }
    if (muss_existieren and try sys.stand(a, pfad, true) == null)
        return fehler(a, "„{s}“ gibt es in den Dokumenten nicht – zuerst mit `app datei kopieren claude:/… app.zig:/` hinbringen", .{rel});
    return pfad;
}

/// Pfad ab den Dokumenten, "" für sie selbst
fn relativ(a: Allocator, pfad: Text) !Text {
    const wurzel = try dokumente(a);
    if (!sys.liegtIn(pfad, wurzel)) return pfad;
    return std.mem.trimStart(u8, pfad[wurzel.len..], "/");
}

fn oderPunkt(t: Text) Text {
    return if (t.len == 0) "." else t;
}

/// Angabe projekt; leer: die Dokumente selbst
fn projektAngabe(x: Argumente) Fehler!Text {
    const w = x.wert("projekt") orelse return "";
    return if (w == .string) w.string else fehler(x.a, "projekt: Text erwartet", .{});
}

const Projekt = struct { pfad: Text, ordner: Text, mit_build: bool };

fn projektLesen(x: Argumente) Fehler!Projekt {
    const a = x.a;
    const pfad = try inDokumente(a, try projektAngabe(x), true);
    if (try sys.istOrdner(a, pfad)) {
        if (try sys.istDatei(a, try sys.verbinden(a, pfad, "build.zig"))) return .{ .pfad = pfad, .ordner = pfad, .mit_build = true };
        const rel = try relativ(a, pfad);
        for (try sys.namen(a, pfad)) |n| {
            if (std.mem.endsWith(u8, n, ".zig"))
                return fehler(a, "„{s}“ hat kein build.zig – eine Datei angeben, z. B. projekt=\"{s}\"", .{ oderPunkt(rel), try sys.verbinden(a, rel, n) });
        }
        return fehler(a, "„{s}“ hat kein build.zig – neues Projekt mit dem Werkzeug zig, argumente=[\"init\"]", .{oderPunkt(rel)});
    }
    if (!std.mem.endsWith(u8, pfad, ".zig")) return fehler(a, "projekt muss ein Ordner mit build.zig oder eine .zig-Datei sein", .{});
    return .{ .pfad = pfad, .ordner = std.fs.path.dirname(pfad).?, .mit_build = false };
}

// ---------------------------------------------------------------------------
// Zig aufrufen
// ---------------------------------------------------------------------------

const Zig = struct {
    pfad: Text,
    fassung: *const fassung.Fassung,
    /// Woher die Wahl kommt, für den Bericht
    grund: Text,
};

fn zigWaehlen(x: Argumente, ordner: Text) Fehler!Zig {
    const a = x.a;
    var f = fassung.STANDARD;
    var grund: Text = "Standard";
    if (try x.text("version")) |v| {
        f = fassung.suchen(v) orelse return fehler(a, "version: eines von {s}, {s}", .{ fassung.ALLE[0].name, fassung.ALLE[1].name });
        grund = "Angabe version";
    } else switch (try fassung.fuerOrdner(a, ordner, try dokumente(a))) {
        .standard => {},
        .datei => |d| {
            f = d.fassung;
            grund = try relativ(a, d.pfad);
        },
        .unbekannt => |u| return fehler(a, "{s} nennt „{s}“ – hier gibt es {s} und {s}", .{ try relativ(a, u.pfad), u.wert, fassung.ALLE[0].name, fassung.ALLE[1].name }),
    }
    const pfad = try fassung.programm(a, f);
    if (!try sys.startbar(a, pfad)) return fehler(a, "Zig {s} fehlt im Paket ({s}) – App bitte neu installieren", .{ f.name, pfad });
    return .{ .pfad = pfad, .fassung = f, .grund = grund };
}

fn cacheBasis(a: Allocator) !Text {
    return sys.verbinden(a, try umgebung.cache(a), "zig-projekte");
}

/// Cache je Projekt außerhalb der Dokumente: lesbarer Name und Prüfsumme des Pfads
fn lokalerCache(a: Allocator, ordner: Text) !Text {
    const r = try relativ(a, ordner);
    const rel = if (r.len == 0) "_dokumente" else r;
    var kurz: std.ArrayList(u8) = .empty;
    var i: usize = 0;
    var zeichen: usize = 0;
    while (i < rel.len and zeichen < 40) : (zeichen += 1) {
        const n = std.unicode.utf8ByteSequenceLength(rel[i]) catch 1;
        const z = rel[i..@min(i + n, rel.len)];
        i += n;
        if (z.len > 1 or std.ascii.isAlphanumeric(z[0]) or z[0] == '-') try kurz.appendSlice(a, z) else try kurz.append(a, '_');
    }
    var h: [32]u8 = undefined;
    std.crypto.hash.sha2.Sha256.hash(rel, &h, .{});
    return std.fmt.allocPrint(a, "{s}/{s}-{x}", .{ try cacheBasis(a), kurz.items, h[0..4] });
}

fn zeitlimit(x: Argumente) Fehler!u32 {
    return x.zahl("zeitlimit_s", ZEIT_STANDARD, ZEIT_MAX);
}

/// Umgebung für Befehle: ohne Farben, Projekt-Cache außerhalb der Dokumente
fn env(a: Allocator, ordner: ?Text) ![:null]?[*:0]const u8 {
    var l: std.ArrayList([2]Text) = .empty;
    try l.append(a, .{ "NO_COLOR", "1" });
    try l.append(a, .{ "TERM", "dumb" });
    if (ordner) |o| try l.append(a, .{ "ZIG_LOCAL_CACHE_DIR", try lokalerCache(a, o) });
    return umgebung.mit(a, l.items);
}

fn mitZig(a: Allocator, z: Zig, rest: []const Text) ![]Text {
    const b = try a.alloc(Text, rest.len + 1);
    b[0] = z.pfad;
    @memcpy(b[1..], rest);
    return b;
}

/// Text für Claude: Kopf (Befehl, Ergebnis, Dauer), Ausgabe, Zusatz (z. B. erzeugte Dateien)
fn bericht(a: Allocator, titel: Text, z: ?Zig, befehl: []const Text, e: sys.Ergebnis, zusatz: Text) !Antwort {
    var l: std.ArrayList(u8) = .empty;
    const s = @as(f64, @floatFromInt(e.dauer_ms)) / 1000;
    if (e.abgebrochen) {
        try l.print(a, "{s}: ABGEBROCHEN nach Zeitlimit ({d:.0} s) in {d:.1} s", .{ titel, s, s });
    } else if (e.rc == 0) {
        try l.print(a, "{s}: OK in {d:.1} s", .{ titel, s });
    } else try l.print(a, "{s}: FEHLER (Rückgabewert {d}) in {d:.1} s", .{ titel, e.rc, s });
    try l.print(a, "\nBefehl: {s}", .{try std.mem.join(a, " ", befehl)});
    if (z) |f| try l.print(a, "\nZig {s} ({s})", .{ f.fassung.name, f.grund });
    const ausgabe = std.mem.trim(u8, try sys.sauber(a, e.ausgabe), sys.RAND);
    try l.print(a, "\n\n--- Ausgabe ---\n{s}", .{if (ausgabe.len > 0) try sys.kuerzen(a, ausgabe, AUSGABE_MAX) else "(keine)"});
    if (zusatz.len > 0) try l.print(a, "\n\n{s}", .{zusatz});
    return .{ .text = l.items, .fehler = !e.gut() };
}

fn anzeige(a: Allocator, rest: []const Text) ![]const Text {
    return std.mem.concat(a, Text, &.{ &.{"zig"}, rest });
}

fn groesse(a: Allocator, n: u64) !Text {
    if (n < 1024) return std.fmt.allocPrint(a, "{d} B", .{n});
    var w = @as(f64, @floatFromInt(n)) / 1024;
    for ([_]Text{ "KB", "MB" }) |e| {
        if (w < 1024) return std.fmt.allocPrint(a, "{d:.1} {s}", .{ w, e });
        w /= 1024;
    }
    return std.fmt.allocPrint(a, "{d:.1} GB", .{w});
}

/// Dateien unter zig-out (neu = in diesem Lauf geschrieben)
fn erzeugnisse(a: Allocator, ordner: Text, seit: i64) !Text {
    const aus = try sys.verbinden(a, ordner, "zig-out");
    const s = try sys.stand(a, aus, false) orelse return "";
    if (s.art != .ordner) return "";
    var l: std.ArrayList(u8) = .empty;
    var n: u32 = 0;
    try erzeugnisseIn(a, aus, seit, &l, &n);
    if (n == 0) return "";
    return std.mem.concat(a, u8, &.{ "Erzeugnisse:", l.items });
}

fn erzeugnisseIn(a: Allocator, ordner: Text, seit: i64, l: *std.ArrayList(u8), n: *u32) !void {
    const alle = try sys.namen(a, ordner);
    for ([_]bool{ false, true }) |unterordner| {
        for (alle) |name| {
            if (n.* > 60) return;
            const p = try sys.verbinden(a, ordner, name);
            const s = try sys.stand(a, p, false) orelse continue;
            if ((s.art == .ordner) != unterordner) continue;
            if (unterordner) {
                try erzeugnisseIn(a, p, seit, l, n);
                continue;
            }
            n.* += 1;
            if (n.* > 60) return l.appendSlice(a, "\n  …");
            try l.print(a, "\n  app.zig:/{s}  {s}{s}{s}", .{
                try relativ(a, p),                             try groesse(a, s.groesse),
                if (s.rechte & 0o100 != 0) " ausführbar" else "",
                if (s.geaendert >= seit - 1) " (neu)" else "",
            });
        }
    }
}

// ---------------------------------------------------------------------------
// Werkzeuge
// ---------------------------------------------------------------------------

fn zigVersion(a: Allocator, x: Argumente) Fehler!Antwort {
    const doku = try dokumente(a);
    const z = try zigWaehlen(x, doku);
    var l: std.ArrayList(u8) = .empty;
    var gut = true;
    for (&fassung.ALLE) |*f| {
        const p = try fassung.programm(a, f);
        const e = try sys.ausfuehren(a, .{ .befehl = &.{ p, "version" }, .ordner = doku, .umgebung = try env(a, null), .limit_s = 60 });
        gut = gut and e.gut();
        try l.print(a, "zig {s} ({s}){s}\n", .{ std.mem.trim(u8, e.ausgabe, sys.RAND), p, if (f == fassung.STANDARD) " – Standard" else "" });
    }
    try l.print(a, "Fassung je Projekt: Datei {s} (eine Zeile, z. B. {s}) oder Angabe version\n", .{ fassung.DATEI, fassung.ALLE[1].name });
    try l.print(a, "Dokumente der App: {s} (Ort app.zig:/ im Dateidienst)\n", .{doku});
    try l.print(a, "Saalburg-Apps: ziel=\"saalburg\" → -target {s} -mcpu {s}\n", .{ SAALBURG_ZIEL, SAALBURG_CPU });
    try l.appendSlice(a, "Netz: keines (Abhängigkeiten als .path ins Projekt legen)\n");
    const caches = [_][2]Text{ .{ "Projekt-Caches", try cacheBasis(a) }, .{ "globaler Cache", try sys.verbinden(a, try umgebung.cache(a), "zig") } };
    for (caches) |c| try l.print(a, "{s}: {s}\n", .{ c[0], if (try sys.istOrdner(a, c[1])) try groesse(a, try sys.umfang(a, c[1])) else "leer" });
    const e = try sys.ausfuehren(a, .{ .befehl = &.{ z.pfad, "env" }, .ordner = doku, .umgebung = try env(a, null), .limit_s = 60 });
    try l.print(a, "\nzig env ({s}):\n{s}", .{ z.fassung.name, std.mem.trim(u8, e.ausgabe, sys.RAND) });
    return .{ .text = l.items, .fehler = !gut };
}

fn projekte(a: Allocator, _: Argumente) Fehler!Antwort {
    const wurzel = try dokumente(a);
    var l: std.ArrayList(u8) = .empty;
    for (try sys.namen(a, wurzel)) |name| {
        if (name[0] == '.') continue;
        const p = try sys.verbinden(a, wurzel, name);
        if (try sys.istOrdner(a, p)) {
            var merkmale: std.ArrayList(Text) = .empty;
            var zigs: u32 = 0;
            var zon = false;
            var aus = false;
            for (try sys.namen(a, p)) |n| {
                if (std.mem.eql(u8, n, "build.zig")) {
                    try merkmale.append(a, "build.zig");
                } else if (std.mem.endsWith(u8, n, ".zig")) {
                    zigs += 1;
                } else if (std.mem.eql(u8, n, "build.zig.zon")) {
                    zon = true;
                } else if (std.mem.eql(u8, n, "zig-out")) aus = true;
            }
            if (zon) try merkmale.append(a, "build.zig.zon");
            if (zigs > 0) try merkmale.append(a, try std.fmt.allocPrint(a, "{d} .zig", .{zigs}));
            if (aus) try merkmale.append(a, "zig-out");
            switch (try fassung.fuerOrdner(a, p, p)) {
                .standard => {},
                .datei => |d| try merkmale.append(a, try std.fmt.allocPrint(a, "Zig {s}", .{d.fassung.name})),
                .unbekannt => |u| try merkmale.append(a, try std.fmt.allocPrint(a, "Zig „{s}“ (gibt es hier nicht)", .{u.wert})),
            }
            try l.print(a, "\n{s}/  {s}", .{ name, if (merkmale.items.len > 0) try std.mem.join(a, ", ", merkmale.items) else "–" });
        } else if (std.mem.endsWith(u8, name, ".zig")) try l.print(a, "\n{s}", .{name});
    }
    if (l.items.len == 0) return .{ .text = "Die Dokumente der App sind leer. Projekt hinbringen: " ++
        "`app datei kopieren claude:/<pfad>/<projekt> app.zig:/` " ++
        "oder neu anlegen: zig mit argumente=[\"init\"], ordner=\"<name>\"." };
    return .{ .text = try std.mem.concat(a, u8, &.{ "Dokumente der App (app.zig:/):", l.items }) };
}

/// Hängt Optimierung, Ziel und CPU an: für `zig build` als -D…, sonst als Schalter des Compilers
fn bauAngaben(x: Argumente, b: *std.ArrayList(Text), mit_build: bool) Fehler!?Text {
    const a = x.a;
    const opt = try x.auswahl("optimierung", &OPTIMIERUNG);
    var ziel = try x.text("ziel");
    var cpu = try x.text("cpu");
    if (ziel) |z| {
        if (std.mem.eql(u8, z, "nativ") or std.mem.eql(u8, z, "native")) {
            ziel = null;
        } else if (std.mem.eql(u8, z, "saalburg")) {
            ziel = SAALBURG_ZIEL;
            cpu = cpu orelse SAALBURG_CPU;
        }
    }
    const angaben = [_]struct { ?Text, Text, Text }{ .{ opt, "-Doptimize=", "-O" }, .{ ziel, "-Dtarget=", "-target" }, .{ cpu, "-Dcpu=", "-mcpu" } };
    for (angaben) |g| {
        const w = g[0] orelse continue;
        if (mit_build) try b.append(a, try std.mem.concat(a, u8, &.{ g[1], w })) else try b.appendSlice(a, &.{ g[2], w });
    }
    return ziel;
}

fn zigBauen(a: Allocator, x: Argumente) Fehler!Antwort {
    const p = try projektLesen(x);
    const schritt = try x.text("schritt");
    const limit = try zeitlimit(x);
    var angaben: std.ArrayList(Text) = .empty;
    const ziel = try bauAngaben(x, &angaben, p.mit_build);
    try angaben.appendSlice(a, try x.liste("argumente"));
    const z = try zigWaehlen(x, p.ordner);
    var b: std.ArrayList(Text) = .empty;
    if (p.mit_build) {
        try b.append(a, "build");
        if (schritt) |s| try b.append(a, s);
        try b.appendSlice(a, &.{ "--summary", "all", "--color", "off" });
    } else {
        if (schritt != null) return fehler(a, "schritt gibt es nur bei Projekten mit build.zig", .{});
        const datei = std.fs.path.basename(p.pfad);
        try sys.ordnerAnlegen(a, try sys.verbinden(a, p.ordner, "zig-out/bin"), 0o755);
        const endung = if (ziel != null and std.mem.indexOf(u8, ziel.?, "windows") != null) ".exe" else "";
        try b.appendSlice(a, &.{ "build-exe", datei, "--color", "off", try std.fmt.allocPrint(a, "-femit-bin=zig-out/bin/{s}{s}", .{ datei[0 .. datei.len - 4], endung }) });
    }
    try b.appendSlice(a, angaben.items);
    const seit = sys.wandSekunden();
    const e = try sys.ausfuehren(a, .{ .befehl = try mitZig(a, z, b.items), .ordner = p.ordner, .umgebung = try env(a, p.ordner), .limit_s = limit, .takt = mcp.takt });
    if (!p.mit_build and !e.gut()) {
        // Nichts gebaut: keine leeren Ordner hinterlassen (rmdir nimmt nur leere)
        for ([_]Text{ "zig-out/bin", "zig-out" }) |o| _ = sys.linux.rmdir(try a.dupeSentinel(u8, try sys.verbinden(a, p.ordner, o), 0));
    }
    const titel = try std.fmt.allocPrint(a, "Bauen {s}", .{try relativ(a, p.pfad)});
    return bericht(a, titel, z, try anzeige(a, b.items), e, try erzeugnisse(a, p.ordner, seit));
}

fn zigTest(a: Allocator, x: Argumente) Fehler!Antwort {
    const p = try projektLesen(x);
    const filter = try x.text("filter");
    const limit = try zeitlimit(x);
    var b: std.ArrayList(Text) = .empty;
    if (p.mit_build) {
        if (filter != null) return fehler(a, "filter geht nur bei .zig-Dateien; bei build.zig über argumente, falls das Projekt eine Option dafür hat", .{});
        try b.appendSlice(a, &.{ "build", "test", "--summary", "all", "--color", "off" });
    } else {
        try b.appendSlice(a, &.{ "test", std.fs.path.basename(p.pfad), "--color", "off" });
        if (filter) |f| try b.appendSlice(a, &.{ "--test-filter", f });
    }
    _ = try bauAngaben(x, &b, p.mit_build);
    try b.appendSlice(a, try x.liste("argumente"));
    const z = try zigWaehlen(x, p.ordner);
    const e = try sys.ausfuehren(a, .{ .befehl = try mitZig(a, z, b.items), .ordner = p.ordner, .umgebung = try env(a, p.ordner), .limit_s = limit, .takt = mcp.takt });
    return bericht(a, try std.fmt.allocPrint(a, "Testen {s}", .{try relativ(a, p.pfad)}), z, try anzeige(a, b.items), e, "");
}

fn programmAusfuehren(a: Allocator, x: Argumente) Fehler!Antwort {
    var ordner = try inDokumente(a, try projektAngabe(x), true);
    if (!try sys.istOrdner(a, ordner)) ordner = std.fs.path.dirname(ordner).?;
    const limit = try zeitlimit(x);
    const prog = try x.text("programm") orelse blk: {
        const bin = try sys.verbinden(a, ordner, "zig-out/bin");
        var kandidaten: std.ArrayList(Text) = .empty;
        for (try sys.namen(a, bin)) |n| if (try sys.istDatei(a, try sys.verbinden(a, bin, n))) try kandidaten.append(a, n);
        if (kandidaten.items.len != 1)
            return fehler(a, "programm angeben (zig-out/bin enthält {s})", .{if (kandidaten.items.len > 0) try std.mem.join(a, ", ", kandidaten.items) else "nichts"});
        break :blk try sys.verbinden(a, "zig-out/bin", kandidaten.items[0]);
    };
    // Nicht über inDokumente(prog) allein: „app.x:/“ gilt nur für Orte, nicht für Programme
    const pfad = try inDokumente(a, try std.mem.concat(a, u8, &.{ "/", try relativ(a, ordner), "/", prog }), true);
    const s = try sys.stand(a, pfad, true);
    if (s == null or s.?.art != .datei) return fehler(a, "„{s}“ ist keine Datei", .{prog});
    var hinweis: Text = "";
    if (s.?.rechte & 0o100 == 0) {
        _ = sys.linux.chmod(try a.dupeSentinel(u8, pfad, 0), s.?.rechte | 0o100);
        hinweis = "Hinweis: war nicht ausführbar (z. B. nach dem Kopieren mit dem Dateidienst), jetzt chmod u+x.\n";
    }
    const eingabe: ?Text = if (x.wert("eingabe")) |w| (if (w == .string) w.string else return fehler(a, "eingabe: Text erwartet", .{})) else null;
    const args = try x.liste("argumente");
    const befehl = try std.mem.concat(a, Text, &.{ &.{pfad}, args });
    const e = try sys.ausfuehren(a, .{ .befehl = befehl, .ordner = ordner, .umgebung = try env(a, null), .limit_s = limit, .eingabe = eingabe, .takt = mcp.takt });
    const gezeigt = if (sys.liegtIn(pfad, ordner)) std.mem.trimStart(u8, pfad[ordner.len..], "/") else pfad;
    var antwort = try bericht(a, try std.fmt.allocPrint(a, "Ausführen {s}", .{try relativ(a, pfad)}), null, try std.mem.concat(a, Text, &.{ &.{gezeigt}, args }), e, "");
    antwort.text = try std.mem.concat(a, u8, &.{ hinweis, antwort.text });
    return antwort;
}

fn zigFmt(a: Allocator, x: Argumente) Fehler!Antwort {
    const pfad = try inDokumente(a, try projektAngabe(x), true);
    const aendern = try x.schalter("aendern");
    const ist_ordner = try sys.istOrdner(a, pfad);
    const ordner = if (ist_ordner) pfad else std.fs.path.dirname(pfad).?;
    const z = try zigWaehlen(x, ordner);
    var b: std.ArrayList(Text) = .empty;
    try b.appendSlice(a, &.{ "fmt", "--color", "off" });
    if (!aendern) try b.append(a, "--check");
    if (ist_ordner and try sys.istOrdner(a, try sys.verbinden(a, ordner, "zig-out"))) try b.appendSlice(a, &.{ "--exclude", "zig-out" });
    try b.append(a, if (ist_ordner) "." else std.fs.path.basename(pfad));
    const e = try sys.ausfuehren(a, .{ .befehl = try mitZig(a, z, b.items), .ordner = ordner, .umgebung = try env(a, null), .limit_s = 120 });
    const unformatiert = !aendern and e.rc == 1 and std.mem.trim(u8, e.ausgabe, sys.RAND).len > 0;
    return bericht(a, if (aendern) "Formatieren" else "Formatierung prüfen", z, try anzeige(a, b.items), e, if (unformatiert) "Die genannten Dateien sind nicht nach zig fmt formatiert (aendern=true formatiert sie)." else "");
}

fn zigBefehl(a: Allocator, x: Argumente) Fehler!Antwort {
    const args = try x.liste("argumente");
    if (args.len == 0) return fehler(a, "argumente: mindestens ein Eintrag", .{});
    const limit = try zeitlimit(x);
    const rel: Text = if (x.wert("ordner")) |w| (if (w == .string) w.string else return fehler(a, "ordner: Text erwartet", .{})) else "";
    const ordner = try inDokumente(a, rel, false);
    const init = std.mem.eql(u8, args[0], "init");
    if (!try sys.istOrdner(a, ordner)) {
        if (!init or try sys.stand(a, ordner, true) != null) return fehler(a, "Ordner „{s}“ gibt es in den Dokumenten nicht", .{rel});
        try sys.ordnerAnlegen(a, ordner, 0o755);
    }
    const z = try zigWaehlen(x, ordner);
    const seit = sys.wandSekunden();
    const e = try sys.ausfuehren(a, .{ .befehl = try mitZig(a, z, args), .ordner = ordner, .umgebung = try env(a, ordner), .limit_s = limit, .takt = mcp.takt });
    const zusatz = if (init and e.gut())
        try std.fmt.allocPrint(a, "Angelegt in app.zig:/{s}: {s}", .{ try relativ(a, ordner), try std.mem.join(a, ", ", try sys.namen(a, ordner)) })
    else
        try erzeugnisse(a, ordner, seit);
    return bericht(a, try std.fmt.allocPrint(a, "zig {s}", .{args[0]}), z, try anzeige(a, args), e, zusatz);
}

fn cacheLeeren(a: Allocator, x: Argumente) Fehler!Antwort {
    var ziele: std.ArrayList(Text) = .empty;
    if (try x.schalter("alles")) {
        try ziele.appendSlice(a, &.{ try cacheBasis(a), try sys.verbinden(a, try umgebung.cache(a), "zig") });
    } else if (try x.text("projekt")) |p| {
        var ordner = try inDokumente(a, p, false);
        if (std.mem.endsWith(u8, ordner, ".zig")) ordner = std.fs.path.dirname(ordner).?;
        try ziele.append(a, try lokalerCache(a, ordner));
    } else return fehler(a, "projekt angeben oder alles=true", .{});
    var frei: u64 = 0;
    for (ziele.items) |z| {
        if (!try sys.istOrdner(a, z)) continue;
        frei += try sys.umfang(a, z);
        try sys.loeschen(a, z);
    }
    return .{ .text = try std.fmt.allocPrint(a, "Cache geleert: {s} frei.", .{try groesse(a, frei)}) };
}

test "Schemas sind gültiges JSON" {
    var arena: std.heap.ArenaAllocator = .init(std.testing.allocator);
    defer arena.deinit();
    try mcp.schemasPruefen(arena.allocator(), &WERKZEUGE);
}
