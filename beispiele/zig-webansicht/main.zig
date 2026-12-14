//! Beispiel „Zig Webansicht“ (Zig 0.16, libwayland-client): ein natives Fenster mit einer
//! Webansicht (Recht „webansicht“, PLATTFORM.md Abschnitt 22). Zeigt eine kleine HTML-Mail mit
//! eingebettetem Bild (cid), Tabelle und Link. Ein Klick auf den Link öffnet nichts: Saalburg
//! kopiert die Adresse (Leiste „Link kopiert“), die App bekommt sie zur Information als Ereignis.
//! Erst auf ausdrücklichen Wunsch – hier die Taste O in der Ansicht – lässt die App den zuletzt
//! geklickten Link über den Dienst der Oberfläche (LINK_OEFFNEN) im Browser öffnen. Ohne Recht oder auf
//! einem Saalburg ohne Webansicht zeigt sie nur ihre Fläche und schreibt den Grund nach stderr –
//! eine echte App fiele hier auf eine Textansicht zurück.
//! Bauen: ./bauen.sh
const std = @import("std");
const linux = std.os.linux;
const wa = @import("saalburg_webansicht");
const c = @cImport({
    @cInclude("wayland-client.h");
    @cInclude("xdg-shell-client-protocol.h");
});

const MAIL =
    \\<!DOCTYPE html><html><head><meta charset="utf-8">
    \\<style>body{font:16px sans-serif;margin:24px;color:#222;background:#fff} td,th{padding:4px 12px}</style></head>
    \\<body><h2>Hallo aus der Webansicht</h2>
    \\<p><img src="cid:punkt@beispiel" width="32" height="32" alt=""> Dieses Bild kommt per cid aus der App.</p>
    \\<table border="1"><tr><th>Was</th><th>Wie</th></tr><tr><td>Skripte</td><td>aus</td></tr>
    \\<tr><td>Netz</td><td>nur freigegebene Bilder</td></tr></table>
    \\<p><a href="https://github.com/timelesstalesclassics/saalburg-katalog">Zum Saalburg-Katalog</a></p>
    \\</body></html>
;

var compositor: ?*c.wl_compositor = null;
var shm: ?*c.wl_shm = null;
var wm: ?*c.xdg_wm_base = null;
var flaeche: ?*c.wl_surface = null;
var breite: i32 = 0;
var hoehe: i32 = 0;
var neu_b: i32 = 0;
var neu_h: i32 = 0;
var ansicht: ?*wa.Ansicht = null;
var ende = false;
/// Kopfzeile der App über der Ansicht (die App zeichnet sie selbst)
const KOPF = 64;

fn sagen(comptime fmt: []const u8, args: anytype) void {
    var b: [600]u8 = undefined;
    const t = std.fmt.bufPrint(&b, fmt ++ "\n", args) catch return;
    _ = linux.write(2, t.ptr, t.len);
}

/// Kleines PNG (blauer Punkt) für cid:punkt@beispiel
fn punktPng(a: std.mem.Allocator) ![]u8 {
    // 1×1 Pixel, Saalburg-Blau; Chromium streckt es auf 32×32
    const png = [_]u8{ 0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a, 0x00, 0x00, 0x00, 0x0d, 0x49, 0x48, 0x44, 0x52, 0x00, 0x00, 0x00, 0x01, 0x00, 0x00, 0x00, 0x01, 0x08, 0x02, 0x00, 0x00, 0x00, 0x90, 0x77, 0x53, 0xde, 0x00, 0x00, 0x00, 0x0c, 0x49, 0x44, 0x41, 0x54, 0x78, 0x9c, 0x63, 0xb0, 0x8d, 0x5c, 0x08, 0x00, 0x02, 0x0e, 0x01, 0x38, 0x98, 0xd5, 0xf0, 0x83, 0x00, 0x00, 0x00, 0x00, 0x49, 0x45, 0x4e, 0x44, 0xae, 0x42, 0x60, 0x82 };
    return a.dupe(u8, &png);
}

/// Zuletzt geklickter Link (http/https), für „im Browser öffnen“ auf Wunsch
var letzter_link: [2048]u8 = undefined;
var letzter_link_n: usize = 0;

// Ereignisse der Ansicht
fn link(_: ?*anyopaque, url: []const u8) void {
    // Nur zur Information: Saalburg hat die Adresse schon in die Zwischenablage gelegt
    sagen("Link geklickt (kopiert): {s}", .{url});
    if ((std.mem.startsWith(u8, url, "https://") or std.mem.startsWith(u8, url, "http://")) and url.len <= letzter_link.len) {
        @memcpy(letzter_link[0..url.len], url);
        letzter_link_n = url.len;
    }
}
fn inhaltshoehe(_: ?*anyopaque, px: i32) void {
    sagen("Höhe des Inhalts: {d} px", .{px});
}
fn taste(_: ?*anyopaque, t: u32, _: u32) void {
    // Esc (1) und Tab (15) geben den Fokus an die App zurück; O (24): ausdrücklicher Wunsch,
    // den zuletzt geklickten Link im Browser zu öffnen
    sagen("Taste aus der Ansicht: {d}", .{t});
    if (t == 24 and letzter_link_n > 0) linkOeffnen(letzter_link[0..letzter_link_n]);
}
fn fehler(_: ?*anyopaque, code: wa.Fehler, t: []const u8) void {
    // .kein_recht: Recht „webansicht“ fehlt oder ist aus → Textansicht zeigen
    sagen("Webansicht: {s} ({s})", .{ @tagName(code), t });
}
const ereignisse = wa.Ereignisse{ .link = link, .hoehe = inhaltshoehe, .taste = taste, .fehler = fehler };

/// LINK_OEFFNEN am Dienst der Oberfläche (eine Verbindung, eine Zeile; PLATTFORM.md Abschnitt 3).
/// Nur auf ausdrückliche Aktion des Nutzers, nie von selbst beim Klick
fn linkOeffnen(url: []const u8) void {
    const s = linux.socket(linux.AF.UNIX, linux.SOCK.STREAM | linux.SOCK.CLOEXEC, 0);
    if (linux.errno(s) != .SUCCESS) return;
    const fd: i32 = @intCast(s);
    defer _ = linux.close(fd);
    var adr = linux.sockaddr.un{ .family = linux.AF.UNIX, .path = undefined };
    @memset(&adr.path, 0);
    const pfad = "/run/wayland/saalburg-dienst";
    @memcpy(adr.path[0..pfad.len], pfad);
    if (linux.errno(linux.connect(fd, @ptrCast(&adr), @sizeOf(linux.sockaddr.un))) != .SUCCESS) return;
    var b: [8300]u8 = undefined;
    const z = std.fmt.bufPrint(&b, "LINK_OEFFNEN {s}\n", .{url}) catch return;
    _ = linux.write(fd, z.ptr, z.len);
    var a: [256]u8 = undefined;
    const n = linux.read(fd, &a, a.len);
    if (linux.errno(n) == .SUCCESS) sagen("Dienst: {s}", .{std.mem.trimEnd(u8, a[0..n], "\n")});
}

fn rechteck() wa.Rechteck {
    return .{ .x = 0, .y = KOPF, .b = breite, .h = @max(0, hoehe - KOPF) };
}

/// App-Fläche: Kopfzeile in Saalburg-Blau, darunter dunkel (die Ansicht liegt darüber)
fn zeichnen() void {
    const stride = breite * 4;
    const groesse: usize = @intCast(stride * hoehe);
    const m = linux.memfd_create("fenster", linux.MFD.CLOEXEC);
    if (linux.errno(m) != .SUCCESS) return;
    const fd: i32 = @intCast(m);
    defer _ = linux.close(fd);
    _ = linux.ftruncate(fd, @intCast(groesse));
    const adr = linux.mmap(null, groesse, .{ .READ = true, .WRITE = true }, .{ .TYPE = .SHARED }, fd, 0);
    if (linux.errno(adr) != .SUCCESS) return;
    const px: [*]u32 = @ptrFromInt(adr);
    for (0..@intCast(breite * hoehe)) |i| px[i] = if (i < @as(usize, @intCast(breite * KOPF))) 0xff3d59a1 else 0xff111218;
    _ = linux.munmap(@ptrFromInt(adr), groesse);
    const pool = c.wl_shm_create_pool(shm, fd, @intCast(groesse));
    const puffer = c.wl_shm_pool_create_buffer(pool, 0, breite, hoehe, stride, c.WL_SHM_FORMAT_XRGB8888);
    c.wl_shm_pool_destroy(pool);
    c.wl_surface_attach(flaeche, puffer, 0, 0);
    c.wl_surface_damage(flaeche, 0, 0, breite, hoehe);
}

fn global(_: ?*anyopaque, reg: ?*c.wl_registry, name: u32, interface: [*c]const u8, version: u32) callconv(.c) void {
    if (wa.global(@ptrCast(reg.?), name, @ptrCast(interface), version)) return;
    const i = std.mem.span(@as([*:0]const u8, @ptrCast(interface)));
    if (std.mem.eql(u8, i, "wl_compositor")) compositor = @ptrCast(c.wl_registry_bind(reg, name, &c.wl_compositor_interface, 4));
    if (std.mem.eql(u8, i, "wl_shm")) shm = @ptrCast(c.wl_registry_bind(reg, name, &c.wl_shm_interface, 1));
    if (std.mem.eql(u8, i, "xdg_wm_base")) wm = @ptrCast(c.wl_registry_bind(reg, name, &c.xdg_wm_base_interface, 1));
}
fn globalWeg(_: ?*anyopaque, _: ?*c.wl_registry, _: u32) callconv(.c) void {}
const registry_l = c.wl_registry_listener{ .global = global, .global_remove = globalWeg };
fn ping(_: ?*anyopaque, w: ?*c.xdg_wm_base, serial: u32) callconv(.c) void {
    c.xdg_wm_base_pong(w, serial);
}
const wm_l = c.xdg_wm_base_listener{ .ping = ping };

fn konfig(_: ?*anyopaque, x: ?*c.xdg_surface, serial: u32) callconv(.c) void {
    c.xdg_surface_ack_configure(x, serial);
    const b = if (neu_b > 0) neu_b else 900;
    const h = if (neu_h > 0) neu_h else 640;
    if (b != breite or h != hoehe) {
        breite = b;
        hoehe = h;
        zeichnen();
        // Lage der Ansicht gilt mit demselben commit wie das neue Bild der App
        if (ansicht) |a| a.verschieben(rechteck());
    }
    if (ansicht == null and wa.verfuegbar()) {
        if (wa.Ansicht.oeffnen(@ptrCast(flaeche.?), rechteck(), ereignisse)) |a| {
            ansicht = a;
            const png = punktPng(std.heap.c_allocator) catch return;
            a.zeigen(MAIL, &.{.{ .cid = "punkt@beispiel", .mime = "image/png", .daten = png }}, false) catch {};
        } else |e| sagen("Webansicht nicht verfügbar: {s}", .{@errorName(e)});
    }
    c.wl_surface_commit(flaeche);
}
const xdg_l = c.xdg_surface_listener{ .configure = konfig };
fn topKonfig(_: ?*anyopaque, _: ?*c.xdg_toplevel, b: i32, h: i32, _: ?*c.wl_array) callconv(.c) void {
    neu_b = b;
    neu_h = h;
}
fn zu(_: ?*anyopaque, _: ?*c.xdg_toplevel) callconv(.c) void {
    ende = true;
}
fn grenzen(_: ?*anyopaque, _: ?*c.xdg_toplevel, _: i32, _: i32) callconv(.c) void {}
fn faehig(_: ?*anyopaque, _: ?*c.xdg_toplevel, _: ?*c.wl_array) callconv(.c) void {}
const top_l = c.xdg_toplevel_listener{ .configure = topKonfig, .close = zu, .configure_bounds = grenzen, .wm_capabilities = faehig };

pub fn main() void {
    const d = c.wl_display_connect(null) orelse return sagen("kein Wayland", .{});
    const reg = c.wl_display_get_registry(d);
    _ = c.wl_registry_add_listener(reg, &registry_l, null);
    _ = c.wl_display_roundtrip(d);
    if (!wa.verfuegbar()) sagen("Dieses Saalburg bietet keine Webansicht (zu alt) – Textansicht", .{});
    _ = c.xdg_wm_base_add_listener(wm, &wm_l, null);
    flaeche = c.wl_compositor_create_surface(compositor);
    const xs = c.xdg_wm_base_get_xdg_surface(wm, flaeche);
    _ = c.xdg_surface_add_listener(xs, &xdg_l, null);
    const top = c.xdg_surface_get_toplevel(xs);
    _ = c.xdg_toplevel_add_listener(top, &top_l, null);
    c.xdg_toplevel_set_title(top, "Zig Webansicht");
    c.xdg_toplevel_set_app_id(top, "zig-webansicht");
    c.wl_surface_commit(flaeche);
    while (!ende and c.wl_display_dispatch(d) >= 0) {}
    if (ansicht) |a| a.schliessen();
}
