//! Programm der App „zig“ für Saalburg.
//!   zig-app konsole              Terminal der App: Shell in den Dokumenten, zig im PATH
//!   zig-app mcp                  MCP-Server für Claude (stdio)
//!   zig-app zig <argumente>      zig in der Fassung des Projekts (.zig-version), sonst Standard
//!   zig-app zig-0.16 <argumente> genau diese Fassung (ebenso zig-0.17)

const std = @import("std");
const sys = @import("sys.zig");
const fassung = @import("fassung.zig");
const Text = sys.Text;

pub fn main(init: std.process.Init.Minimal) u8 {
    return lauf(init) catch |e| {
        std.debug.print("zig-app: {s}\n", .{@errorName(e)});
        return 1;
    };
}

fn lauf(init: std.process.Init.Minimal) !u8 {
    var arena: std.heap.ArenaAllocator = .init(std.heap.page_allocator);
    const a = arena.allocator();
    const umgebung: sys.Umgebung = try .lesen_(a, init.environ.block.slice);
    var args: std.ArrayList(Text) = .empty;
    for (init.args.vector) |z| try args.append(a, std.mem.span(z));
    const art = if (args.items.len > 1) args.items[1] else "";
    if (std.mem.eql(u8, art, "konsole")) return @import("konsole.zig").starten(a, umgebung);
    if (std.mem.eql(u8, art, "mcp")) return @import("werkzeuge.zig").starten(umgebung);
    if (std.mem.eql(u8, art, "zig")) return zigStarten(a, umgebung, null, args.items[2..]);
    if (std.mem.startsWith(u8, art, "zig-")) {
        if (fassung.suchen(art[4..])) |f| return zigStarten(a, umgebung, f, args.items[2..]);
    }
    std.debug.print("Aufruf: zig-app konsole | mcp | zig … | zig-0.17 … | zig-0.16 …\n", .{});
    return 2;
}

/// Ersetzt sich durch das zig der gewünschten Fassung
fn zigStarten(a: sys.Allocator, umgebung: sys.Umgebung, fest: ?*const fassung.Fassung, rest: []const Text) !u8 {
    const f = fest orelse blk: {
        var b: [4096]u8 = undefined;
        const n = sys.linux.getcwd(&b, b.len);
        const hier = if (sys.ok(n) and b[0] == '/') std.mem.sliceTo(&b, 0) else break :blk fassung.STANDARD;
        // In den Dokumenten zählt nur, was dort liegt; sonst alles bis zur Wurzel
        const dokumente = try sys.echterPfad(a, try sys.verbinden(a, umgebung.home(), "Dokumente"));
        switch (try fassung.fuerOrdner(a, hier, if (sys.liegtIn(hier, dokumente)) dokumente else "/")) {
            .standard => break :blk fassung.STANDARD,
            .datei => |d| break :blk d.fassung,
            .unbekannt => |u| {
                std.debug.print("zig: {s} nennt „{s}“ – hier gibt es ", .{ u.pfad, u.wert });
                for (fassung.ALLE, 0..) |x, i| std.debug.print("{s}{s}", .{ if (i > 0) " und " else "", x.name });
                std.debug.print("\n", .{});
                return 1;
            },
        }
    };
    const pfad = try fassung.programm(a, f);
    var argv: std.ArrayList(Text) = .empty;
    try argv.append(a, pfad);
    try argv.appendSlice(a, rest);
    const v = try sys.argumente(a, argv.items);
    _ = sys.linux.execve(v[0].?, v, try umgebung.mit(a, &.{}));
    std.debug.print("zig {s} fehlt im Paket ({s}) – App bitte neu installieren\n", .{ f.name, pfad });
    return 127;
}

test {
    _ = sys;
    _ = fassung;
    _ = @import("mcp.zig");
    _ = @import("werkzeuge.zig");
    _ = @import("konsole.zig");
}
