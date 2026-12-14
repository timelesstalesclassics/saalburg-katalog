//! Webansicht für native Apps – Baustein zum Kopieren (Zig 0.16, libwayland-client).
//! Beschreibung: PLATTFORM.md, Abschnitt „Webansicht für native Apps“.
//!
//! Eine native App (art = programm) mit dem Recht „webansicht“ lässt Saalburg ein HTML-Dokument
//! (z. B. eine Mail) in einem Rechteck ihres eigenen Fensters zeigen. Saalburg startet dafür ein
//! eigenes, eingesperrtes Chromium: ohne Skripte, ohne Cookies, ohne Netz, ohne Zugriff auf die
//! Daten der App. Die App bekommt nur Ereignisse zurück (Link geklickt, Höhe des Inhalts, …).
//!
//!   // 1. Im Listener der wl_registry (global): das Angebot von Saalburg merken
//!   if (webansicht.global(registry, name, interface, version)) return;
//!
//!   // 2. Nach dem ersten configure des Fensters: Ansicht öffnen
//!   const ansicht = webansicht.Ansicht.oeffnen(flaeche, .{ .x = 0, .y = 80, .b = 800, .h = 520 }, .{
//!       .ctx = &app, .link = linkGeklickt, .hoehe = inhaltshoehe, .taste = taste, .fehler = fehler,
//!   }) catch |e| return textAnzeigen(e);        // error.NichtVerfuegbar: Saalburg zu alt
//!
//!   // 3. Zeigen (ersetzt das vorige Dokument); eingebettete Bilder über ihre cid
//!   try ansicht.zeigen(html, &.{.{ .cid = "logo@firma", .mime = "image/png", .daten = png }}, false);
//!
//!   // 4. Lage ändern (gilt mit dem nächsten wl_surface_commit der Fläche)
//!   ansicht.verschieben(.{ .x = 0, .y = 80, .b = neue_breite, .h = neue_hoehe });
//!   wl_surface_commit(flaeche);
//!
//!   // 5. Schließen
//!   ansicht.schliessen();
//!
//! Ohne Recht (oder ausgeschaltet) kommt das Ereignis fehler mit .kein_recht – dann auf Text
//! zurückfallen. Die Ereignisse kommen im normalen Ablauf von wl_display_dispatch.
//!
//! Bauen: gegen libwayland-client linken (-lwayland-client, -lc); dieser Baustein braucht
//! keinen wayland-scanner. Apps ohne libwayland sprechen die Schnittstelle direkt (Opcodes und
//! Signaturen in PLATTFORM.md).

const std = @import("std");
const linux = std.os.linux;

pub const Rechteck = struct { x: i32, y: i32, b: i32, h: i32 };

/// Eingebettetes Bild einer Mail (cid:<cid> im HTML)
pub const Bild = struct { cid: []const u8, mime: []const u8, daten: []const u8 };

pub const Fehler = enum(u32) {
    /// Recht „webansicht“ fehlt in der app.conf oder ist in den Einstellungen aus
    kein_recht = 1,
    /// höchstens 4 Ansichten je App
    zu_viele = 2,
    /// Ansicht startet nicht (Chromium fehlt o. Ä.)
    start = 3,
    /// Ansicht beendet (abgestürzt); neu öffnen
    beendet = 4,
    /// HTML oder Bild zu groß (je höchstens 32 MB)
    zu_gross = 5,
    /// ungültige Angaben
    ungueltig = 6,
    _,
};

/// Rückrufe der Ansicht (alle optional); ctx bekommt jeder Rückruf als erstes Argument
pub const Ereignisse = struct {
    ctx: ?*anyopaque = null,
    /// Chromium läuft (Dokumente vorher werden gepuffert und danach gezeigt)
    bereit: ?*const fn (?*anyopaque) void = null,
    /// Dokument Nummer n (zählt die Aufrufe von zeigen ab 1) ist geladen
    geladen: ?*const fn (?*anyopaque, u32) void = null,
    /// Link geklickt (die Ansicht navigiert nie); öffnen z. B. über den Dienst der Oberfläche
    link: ?*const fn (?*anyopaque, []const u8) void = null,
    /// Höhe des Inhalts in Pixeln (nach dem Laden und nach Größenänderungen)
    hoehe: ?*const fn (?*anyopaque, i32) void = null,
    /// Taste, die die Ansicht nicht braucht (evdev-Code, XKB-Umschaltmaske; Esc=1, Tab=15):
    /// bei Esc und Tab hat danach wieder die App den Tastaturfokus
    taste: ?*const fn (?*anyopaque, u32, u32) void = null,
    /// in der Ansicht wurde Text kopiert
    kopiert: ?*const fn (?*anyopaque) void = null,
    fehler: ?*const fn (?*anyopaque, Fehler, []const u8) void = null,
};

pub const Fehlermeldung = error{ NichtVerfuegbar, Speicher, Wayland };

// ---------------------------------------------------------------------------
// libwayland-client (nur die Kernfunktionen, keine erzeugten Kopfdateien)
// ---------------------------------------------------------------------------

const Message = extern struct { name: [*:0]const u8, signature: [*:0]const u8, types: [*]const ?*const Interface };
const Interface = extern struct {
    name: [*:0]const u8,
    version: c_int,
    method_count: c_int,
    methods: [*]const Message,
    event_count: c_int,
    events: [*]const Message,
};

extern const wl_surface_interface: Interface;
extern fn wl_proxy_marshal_flags(proxy: *anyopaque, opcode: u32, interface: ?*const Interface, version: u32, flags: u32, ...) ?*anyopaque;
extern fn wl_proxy_add_listener(proxy: *anyopaque, implementation: *const anyopaque, data: ?*anyopaque) c_int;
extern fn wl_proxy_get_version(proxy: *anyopaque) u32;
const MARSHAL_ZERSTOEREN: u32 = 1;

const leer = [_]?*const Interface{ null, null, null, null };
const ansicht_typen = [_]?*const Interface{ &ansicht_schnittstelle, &wl_surface_interface };

const manager_schnittstelle = Interface{
    .name = "saalburg_webansicht_manager_v1",
    .version = 1,
    .method_count = 2,
    .methods = &[_]Message{
        .{ .name = "destroy", .signature = "", .types = &leer },
        .{ .name = "get_webansicht", .signature = "no", .types = &ansicht_typen },
    },
    .event_count = 0,
    .events = &[_]Message{},
};

const ansicht_schnittstelle: Interface = .{
    .name = "saalburg_webansicht_v1",
    .version = 1,
    .method_count = 5,
    .methods = &[_]Message{
        .{ .name = "destroy", .signature = "", .types = &leer },
        .{ .name = "set_rechteck", .signature = "iiii", .types = &leer },
        .{ .name = "bild", .signature = "sshu", .types = &leer },
        .{ .name = "zeigen", .signature = "huu", .types = &leer },
        .{ .name = "fokus", .signature = "", .types = &leer },
    },
    .event_count = 8,
    .events = &[_]Message{
        .{ .name = "bereit", .signature = "", .types = &leer },
        .{ .name = "geladen", .signature = "u", .types = &leer },
        .{ .name = "link_geklickt", .signature = "s", .types = &leer },
        .{ .name = "link_lang", .signature = "hu", .types = &leer },
        .{ .name = "inhaltshoehe", .signature = "i", .types = &leer },
        .{ .name = "taste", .signature = "uu", .types = &leer },
        .{ .name = "kopiert", .signature = "", .types = &leer },
        .{ .name = "fehler", .signature = "us", .types = &leer },
    },
};

/// Angebot von Saalburg (gebunden in global)
var manager: ?*anyopaque = null;

/// Aus dem Listener der wl_registry aufrufen (Ereignis global). true: war die Webansicht
/// (gebunden), false: eine andere Schnittstelle.
pub fn global(registry: *anyopaque, name: u32, interface: [*:0]const u8, version: u32) bool {
    if (!std.mem.eql(u8, std.mem.span(interface), "saalburg_webansicht_manager_v1")) return false;
    if (manager != null or version < 1) return true;
    manager = wl_proxy_marshal_flags(registry, 0, &manager_schnittstelle, 1, 0, name, manager_schnittstelle.name, @as(u32, 1), @as(?*anyopaque, null));
    return true;
}

/// Bietet dieses Saalburg die Webansicht an? (Erst nach dem ersten Roundtrip der Registry.)
pub fn verfuegbar() bool {
    return manager != null;
}

pub const Ansicht = struct {
    proxy: *anyopaque,
    ev: Ereignisse,
    /// Letzter Fehler (null: keiner); nach .kein_recht bleibt die Ansicht wirkungslos
    letzter_fehler: ?Fehler = null,
    ist_bereit: bool = false,

    /// Ansicht für eine Fläche der App anlegen. Das Recht prüft Saalburg: ohne kommt gleich
    /// das Ereignis fehler(.kein_recht). error.NichtVerfuegbar: Saalburg bietet sie nicht an.
    pub fn oeffnen(flaeche: *anyopaque, r: Rechteck, ev: Ereignisse) Fehlermeldung!*Ansicht {
        const m = manager orelse return error.NichtVerfuegbar;
        const a = std.heap.c_allocator.create(Ansicht) catch return error.Speicher;
        const p = wl_proxy_marshal_flags(m, 1, &ansicht_schnittstelle, 1, 0, @as(?*anyopaque, null), flaeche) orelse {
            std.heap.c_allocator.destroy(a);
            return error.Wayland;
        };
        a.* = .{ .proxy = p, .ev = ev };
        _ = wl_proxy_add_listener(p, @ptrCast(&zuhoerer), a);
        a.verschieben(r);
        return a;
    }

    /// Lage und Größe in der Fläche (logische Pixel; gilt mit dem nächsten commit der Fläche).
    /// Breite oder Höhe 0 versteckt die Ansicht.
    pub fn verschieben(a: *Ansicht, r: Rechteck) void {
        _ = wl_proxy_marshal_flags(a.proxy, 1, null, 1, 0, r.x, r.y, r.b, r.h);
    }

    /// HTML (UTF-8) zeigen; ersetzt das vorige Dokument. externe_bilder: Bilder, CSS und
    /// Schriften von fremden Servern laden (nur GET über http/https, ohne Cookies und Referrer).
    pub fn zeigen(a: *Ansicht, html: []const u8, bilder: []const Bild, externe_bilder: bool) Fehlermeldung!void {
        for (bilder) |b| {
            var cid_z: [1024]u8 = undefined;
            var mime_z: [128]u8 = undefined;
            if (b.cid.len >= cid_z.len or b.mime.len >= mime_z.len) continue;
            @memcpy(cid_z[0..b.cid.len], b.cid);
            cid_z[b.cid.len] = 0;
            @memcpy(mime_z[0..b.mime.len], b.mime);
            mime_z[b.mime.len] = 0;
            const fd = speicherDatei(b.daten) orelse return error.Speicher;
            defer _ = linux.close(fd);
            _ = wl_proxy_marshal_flags(a.proxy, 2, null, 1, 0, @as([*:0]const u8, @ptrCast(&cid_z)), @as([*:0]const u8, @ptrCast(&mime_z)), @as(c_int, fd), @as(u32, @intCast(b.daten.len)));
        }
        const fd = speicherDatei(html) orelse return error.Speicher;
        defer _ = linux.close(fd);
        _ = wl_proxy_marshal_flags(a.proxy, 3, null, 1, 0, @as(c_int, fd), @as(u32, @intCast(html.len)), @as(u32, if (externe_bilder) 1 else 0));
    }

    /// Tastaturfokus in die Ansicht (sonst bekommt sie ihn mit einem Klick hinein)
    pub fn fokus(a: *Ansicht) void {
        _ = wl_proxy_marshal_flags(a.proxy, 4, null, 1, 0);
    }

    /// Ansicht schließen (Chromium wird beendet); a ist danach ungültig
    pub fn schliessen(a: *Ansicht) void {
        _ = wl_proxy_marshal_flags(a.proxy, 0, null, 1, MARSHAL_ZERSTOEREN);
        std.heap.c_allocator.destroy(a);
    }
};

/// Daten in eine versiegelte Speicherdatei (memfd) für die Übergabe an Saalburg
fn speicherDatei(daten: []const u8) ?i32 {
    const r = linux.memfd_create("webansicht", linux.MFD.CLOEXEC | linux.MFD.ALLOW_SEALING);
    if (linux.errno(r) != .SUCCESS) return null;
    const fd: i32 = @intCast(r);
    var rest = daten;
    while (rest.len > 0) {
        const n = linux.write(fd, rest.ptr, rest.len);
        if (linux.errno(n) == .INTR) continue;
        if (linux.errno(n) != .SUCCESS or n == 0) {
            _ = linux.close(fd);
            return null;
        }
        rest = rest[n..];
    }
    // F_ADD_SEALS: SHRINK | GROW | WRITE | SEAL
    _ = linux.fcntl(fd, 1033, 0x0002 | 0x0004 | 0x0008 | 0x0001);
    return fd;
}

// ---------------------------------------------------------------------------
// Ereignisse (Reihenfolge wie in der Schnittstelle)
// ---------------------------------------------------------------------------

fn evBereit(data: ?*anyopaque, _: *anyopaque) callconv(.c) void {
    const a: *Ansicht = @ptrCast(@alignCast(data.?));
    a.ist_bereit = true;
    if (a.ev.bereit) |f| f(a.ev.ctx);
}
fn evGeladen(data: ?*anyopaque, _: *anyopaque, n: u32) callconv(.c) void {
    const a: *Ansicht = @ptrCast(@alignCast(data.?));
    if (a.ev.geladen) |f| f(a.ev.ctx, n);
}
fn evLink(data: ?*anyopaque, _: *anyopaque, url: ?[*:0]const u8) callconv(.c) void {
    const a: *Ansicht = @ptrCast(@alignCast(data.?));
    if (a.ev.link) |f| f(a.ev.ctx, if (url) |u| std.mem.span(u) else "");
}
fn evLinkLang(data: ?*anyopaque, _: *anyopaque, fd: i32, groesse: u32) callconv(.c) void {
    const a: *Ansicht = @ptrCast(@alignCast(data.?));
    defer _ = linux.close(fd);
    const f = a.ev.link orelse return;
    const puffer = std.heap.c_allocator.alloc(u8, groesse) catch return;
    defer std.heap.c_allocator.free(puffer);
    var pos: usize = 0;
    while (pos < groesse) {
        const n = linux.pread(fd, puffer.ptr + pos, groesse - pos, @intCast(pos));
        if (linux.errno(n) != .SUCCESS or n == 0) return;
        pos += n;
    }
    f(a.ev.ctx, puffer);
}
fn evHoehe(data: ?*anyopaque, _: *anyopaque, px: i32) callconv(.c) void {
    const a: *Ansicht = @ptrCast(@alignCast(data.?));
    if (a.ev.hoehe) |f| f(a.ev.ctx, px);
}
fn evTaste(data: ?*anyopaque, _: *anyopaque, taste: u32, mods: u32) callconv(.c) void {
    const a: *Ansicht = @ptrCast(@alignCast(data.?));
    if (a.ev.taste) |f| f(a.ev.ctx, taste, mods);
}
fn evKopiert(data: ?*anyopaque, _: *anyopaque) callconv(.c) void {
    const a: *Ansicht = @ptrCast(@alignCast(data.?));
    if (a.ev.kopiert) |f| f(a.ev.ctx);
}
fn evFehler(data: ?*anyopaque, _: *anyopaque, code: u32, t: ?[*:0]const u8) callconv(.c) void {
    const a: *Ansicht = @ptrCast(@alignCast(data.?));
    const fe: Fehler = @enumFromInt(code);
    a.letzter_fehler = fe;
    if (a.ev.fehler) |f| f(a.ev.ctx, fe, if (t) |x| std.mem.span(x) else "");
}

const Zuhoerer = extern struct {
    bereit: *const fn (?*anyopaque, *anyopaque) callconv(.c) void = evBereit,
    geladen: *const fn (?*anyopaque, *anyopaque, u32) callconv(.c) void = evGeladen,
    link: *const fn (?*anyopaque, *anyopaque, ?[*:0]const u8) callconv(.c) void = evLink,
    link_lang: *const fn (?*anyopaque, *anyopaque, i32, u32) callconv(.c) void = evLinkLang,
    hoehe: *const fn (?*anyopaque, *anyopaque, i32) callconv(.c) void = evHoehe,
    taste: *const fn (?*anyopaque, *anyopaque, u32, u32) callconv(.c) void = evTaste,
    kopiert: *const fn (?*anyopaque, *anyopaque) callconv(.c) void = evKopiert,
    fehler: *const fn (?*anyopaque, *anyopaque, u32, ?[*:0]const u8) callconv(.c) void = evFehler,
};
const zuhoerer = Zuhoerer{};
