//! Kleiner MCP-Server über stdio (JSON-RPC 2.0, eine Nachricht je Zeile) für Werkzeug-Apps.
//!
//! Muster „Werkzeug-App mit MCP“:
//!   - Die App bringt ihr Werkzeug im Paket mit; der MCP-Server (app.conf `verbindung`) läuft in
//!     ihrer Sandbox und braucht die laufende App nicht.
//!   - Gearbeitet wird nur in den Dokumenten der App. Claude bringt Projekte mit dem Dateidienst
//!     hin und holt Ergebnisse genauso zurück. Caches liegen außerhalb der Dokumente.
//!   - Jeder Befehl läuft in einer eigenen Prozessgruppe mit Zeitlimit; Ausgabe und Rückgabewert
//!     gehen als Text zurück, zu lange Ausgaben gekürzt.

const std = @import("std");
const sys = @import("sys.zig");
const Text = sys.Text;
const Wert = std.json.Value;

const PROTOKOLL = "2025-06-18";
/// Längste angenommene Zeile
const ZEILE_MAX = 32 << 20;

pub const Antwort = struct { text: Text, fehler: bool = false };

pub const Werkzeug = struct {
    name: Text,
    beschreibung: Text,
    /// JSON-Objekt der Eigenschaften (inputSchema.properties)
    eigenschaften: Text = "{}",
    pflicht: []const Text = &.{},
    funktion: *const fn (sys.Allocator, Argumente) Fehler!Antwort,
};

pub const Fehler = error{ Werkzeug, OutOfMemory, ZuVieleLinks, PaketUnbekannt, Nullzeichen, StartFehler };

/// Text zu error.Werkzeug: Fehler, den Claude lesen soll (isError)
var meldung: Text = "";

pub fn fehler(a: sys.Allocator, comptime fmt: Text, args: anytype) Fehler {
    meldung = try std.fmt.allocPrint(a, fmt, args);
    return error.Werkzeug;
}

pub const Argumente = struct {
    a: sys.Allocator,
    objekt: ?std.json.ObjectMap,

    pub fn wert(x: Argumente, name: Text) ?Wert {
        const w = (x.objekt orelse return null).get(name) orelse return null;
        return if (w == .null) null else w;
    }

    pub fn text(x: Argumente, name: Text) Fehler!?Text {
        const w = x.wert(name) orelse return null;
        const t = if (w == .string) std.mem.trim(u8, w.string, sys.RAND) else "";
        if (t.len == 0) return fehler(x.a, "{s}: Text erwartet", .{name});
        if (std.mem.indexOfScalar(u8, t, 0) != null) return error.Nullzeichen;
        return t;
    }

    pub fn auswahl(x: Argumente, name: Text, erlaubt: []const Text) Fehler!?Text {
        const t = try x.text(name) orelse return null;
        for (erlaubt) |e| if (std.mem.eql(u8, e, t)) return t;
        return fehler(x.a, "{s}: eines von {s}", .{ name, try std.mem.join(x.a, ", ", erlaubt) });
    }

    pub fn liste(x: Argumente, name: Text) Fehler![]const Text {
        const w = x.wert(name) orelse return &.{};
        var l: std.ArrayList(Text) = .empty;
        if (w == .array) {
            for (w.array.items) |e| {
                if (e != .string) break;
                try l.append(x.a, e.string);
            } else return l.items;
        }
        return fehler(x.a, "{s}: Liste aus Texten erwartet", .{name});
    }

    pub fn schalter(x: Argumente, name: Text) Fehler!bool {
        const w = x.wert(name) orelse return false;
        return if (w == .bool) w.bool else fehler(x.a, "{s}: true oder false", .{name});
    }

    pub fn zahl(x: Argumente, name: Text, standard: u32, hoechstens: u32) Fehler!u32 {
        const w = x.wert(name) orelse return standard;
        if (w == .integer and w.integer >= 1 and w.integer <= hoechstens) return @intCast(w.integer);
        return fehler(x.a, "{s}: ganze Zahl von 1 bis {d}", .{ name, hoechstens });
    }
};

pub const Server = struct {
    name: Text,
    version: Text,
    anleitung: Text,
    werkzeuge: []const Werkzeug,
};

/// Marke für Fortschritt der laufenden Anfrage (progressToken), sonst null
var marke: ?Wert = null;

pub fn takt(sekunden: u64) void {
    const m = marke orelse return;
    var puffer: [2048]u8 = undefined;
    var w: std.Io.Writer = .fixed(&puffer);
    var text: [40]u8 = undefined;
    std.json.Stringify.value(.{
        .jsonrpc = "2.0",
        .method = "notifications/progress",
        .params = .{
            .progressToken = m,
            .progress = sekunden,
            .message = std.fmt.bufPrint(&text, "läuft seit {d} s", .{sekunden}) catch return,
        },
    }, .{}, &w) catch return;
    w.writeByte('\n') catch return;
    _ = sys.schreiben(1, w.buffered());
}

fn senden(a: sys.Allocator, nr: Wert, feld: Text, inhalt: anytype) !void {
    var w: std.Io.Writer.Allocating = .init(a);
    var s: std.json.Stringify = .{ .writer = &w.writer };
    try s.beginObject();
    try s.objectField("jsonrpc");
    try s.write("2.0");
    try s.objectField("id");
    try s.write(nr);
    try s.objectField(feld);
    try s.write(inhalt);
    try s.endObject();
    try w.writer.writeByte('\n');
    _ = sys.schreiben(1, w.written());
}

fn sendenFehler(a: sys.Allocator, nr: Wert, code: i32, text: Text) !void {
    try senden(a, nr, "error", .{ .code = code, .message = try sys.sauber(a, text) });
}

fn sendenText(a: sys.Allocator, nr: Wert, text: Text, ist_fehler: bool) !void {
    const inhalt = [_]struct { type: Text, text: Text }{.{ .type = "text", .text = try sys.sauber(a, text) }};
    if (ist_fehler) try senden(a, nr, "result", .{ .content = inhalt, .isError = true }) else try senden(a, nr, "result", .{ .content = inhalt });
}

fn feldVon(w: ?Wert, name: Text) ?Wert {
    const o = w orelse return null;
    if (o != .object) return null;
    const f = o.object.get(name) orelse return null;
    return if (f == .null) null else f;
}

fn leer(w: Wert) bool {
    return switch (w) {
        .null => true,
        .bool => |b| !b,
        .integer => |i| i == 0,
        .float => |f| f == 0,
        .string => |t| t.len == 0,
        .array => |l| l.items.len == 0,
        .object => |o| o.count() == 0,
        else => false,
    };
}

fn schema(a: sys.Allocator, w: *const Werkzeug) !Wert {
    const eigenschaften = std.json.parseFromSliceLeaky(Wert, a, w.eigenschaften, .{}) catch unreachable; // geprüft in „test Schemas“
    var pflicht: std.json.Array = .init(a);
    for (w.pflicht) |p| try pflicht.append(.{ .string = p });
    var o: std.json.ObjectMap = .empty;
    try o.put(a, "type", .{ .string = "object" });
    try o.put(a, "properties", eigenschaften);
    try o.put(a, "required", .{ .array = pflicht });
    try o.put(a, "additionalProperties", .{ .bool = false });
    return .{ .object = o };
}

fn aufruf(a: sys.Allocator, server: *const Server, nr: Wert, p: ?Wert) !void {
    const name_w = feldVon(p, "name");
    const name = if (name_w != null and name_w.? == .string) name_w.?.string else "";
    const w = for (server.werkzeuge) |*w| {
        if (std.mem.eql(u8, w.name, name)) break w;
    } else return sendenFehler(a, nr, -32602, try std.fmt.allocPrint(a, "unbekanntes Werkzeug: {s}", .{name}));

    var x: Argumente = .{ .a = a, .objekt = null };
    if (feldVon(p, "arguments")) |arg| if (!leer(arg)) {
        if (arg != .object) return sendenFehler(a, nr, -32602, "arguments muss ein Objekt sein");
        x.objekt = arg.object;
    };
    // Nur bekannte Argumente, alle Pflichtangaben
    const erlaubt = (try schema(a, w)).object.get("properties").?.object;
    var text: std.ArrayList(u8) = .empty;
    if (x.objekt) |o| for (o.keys()) |k| {
        if (erlaubt.contains(k)) continue;
        try text.appendSlice(a, if (text.items.len == 0) "unbekannte Argumente: " else ", ");
        try text.appendSlice(a, k);
    };
    var fehlt = false;
    for (w.pflicht) |k| {
        if (x.objekt != null and x.objekt.?.contains(k)) continue;
        try text.appendSlice(a, if (fehlt) ", " else if (text.items.len > 0) "; es fehlt: " else "es fehlt: ");
        try text.appendSlice(a, k);
        fehlt = true;
    }
    if (text.items.len > 0) return sendenText(a, nr, text.items, true);

    marke = feldVon(feldVon(p, "_meta"), "progressToken");
    defer marke = null;
    const antwort = w.funktion(a, x) catch |e| switch (e) {
        error.Werkzeug => Antwort{ .text = meldung, .fehler = true },
        error.Nullzeichen => Antwort{ .text = "Nullzeichen in Pfaden und Argumenten gehen nicht", .fehler = true },
        error.ZuVieleLinks => Antwort{ .text = "zu viele Links im Pfad", .fehler = true },
        error.StartFehler => Antwort{ .text = "das Programm lässt sich nicht starten", .fehler = true },
        error.OutOfMemory, error.PaketUnbekannt => Antwort{ .text = try std.fmt.allocPrint(a, "interner Fehler: {s}", .{@errorName(e)}), .fehler = true },
    };
    try sendenText(a, nr, antwort.text, antwort.fehler);
}

fn behandeln(a: sys.Allocator, server: *const Server, n: Wert) !void {
    // Benachrichtigungen (initialized, cancelled …) haben keine id
    if (n != .object) return;
    const nr = n.object.get("id") orelse return;
    const m_w = feldVon(n, "method");
    const m = if (m_w != null and m_w.? == .string) m_w.?.string else "";
    const p = feldVon(n, "params");
    if (std.mem.eql(u8, m, "initialize")) {
        const pv = feldVon(p, "protocolVersion");
        try senden(a, nr, "result", .{
            .protocolVersion = if (pv != null and pv.? == .string and pv.?.string.len > 0) pv.?.string else PROTOKOLL,
            .capabilities = .{ .tools = struct {}{} },
            .serverInfo = .{ .name = server.name, .version = server.version },
            .instructions = server.anleitung,
        });
    } else if (std.mem.eql(u8, m, "tools/list")) {
        const Eintrag = struct { name: Text, description: Text, inputSchema: Wert };
        var l: std.ArrayList(Eintrag) = .empty;
        for (server.werkzeuge) |*w| try l.append(a, .{ .name = w.name, .description = w.beschreibung, .inputSchema = try schema(a, w) });
        try senden(a, nr, "result", .{ .tools = l.items });
    } else if (std.mem.eql(u8, m, "tools/call")) {
        try aufruf(a, server, nr, p);
    } else if (std.mem.eql(u8, m, "ping")) {
        try senden(a, nr, "result", struct {}{});
    } else try sendenFehler(a, nr, -32601, try std.fmt.allocPrint(a, "unbekannte Methode: {s}", .{m}));
}

/// Liest Anfragen von stdin, bis es zugeht
pub fn laufen(server: *const Server) !void {
    const gpa = std.heap.page_allocator;
    var arena: std.heap.ArenaAllocator = .init(gpa);
    defer arena.deinit();
    var puffer: std.ArrayList(u8) = .empty;
    defer puffer.deinit(gpa);
    var geprueft: usize = 0;
    while (true) {
        if (std.mem.indexOfScalarPos(u8, puffer.items, geprueft, '\n')) |ende| {
            const zeile = std.mem.trim(u8, puffer.items[0..ende], sys.RAND);
            if (zeile.len > 0) {
                const a = arena.allocator();
                if (std.json.parseFromSliceLeaky(Wert, a, zeile, .{ .duplicate_field_behavior = .use_last })) |n|
                    try behandeln(a, server, n)
                else |_|
                    try sendenFehler(a, .null, -32700, "kein gültiges JSON");
                _ = arena.reset(.{ .retain_with_limit = 1 << 20 });
            }
            const rest = puffer.items.len - ende - 1;
            std.mem.copyForwards(u8, puffer.items[0..rest], puffer.items[ende + 1 ..]);
            puffer.shrinkRetainingCapacity(rest);
            geprueft = 0;
            continue;
        }
        geprueft = puffer.items.len;
        if (puffer.items.len > ZEILE_MAX) return error.ZeileZuLang;
        try puffer.ensureUnusedCapacity(gpa, 65536);
        const platz = puffer.unusedCapacitySlice();
        const n = sys.linux.read(0, platz.ptr, platz.len);
        if (sys.linux.errno(n) == .INTR) continue;
        if (!sys.ok(n) or n == 0) return;
        puffer.items.len += n;
    }
}

pub fn schemasPruefen(a: sys.Allocator, werkzeuge: []const Werkzeug) !void {
    for (werkzeuge) |w| {
        const o = try std.json.parseFromSliceLeaky(Wert, a, w.eigenschaften, .{});
        for (w.pflicht) |p| if (!o.object.contains(p)) return error.PflichtOhneEigenschaft;
    }
}
