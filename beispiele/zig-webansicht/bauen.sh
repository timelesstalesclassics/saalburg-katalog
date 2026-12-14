#!/bin/sh
# Baut das Beispiel gegen den Sysroot des veröffentlichten Saalburg (wie zig-fenster in
# saalburg-test): dynamisch gegen libwayland-client, xdg-shell mit wayland-scanner. Der Baustein
# saalburg_webansicht.zig braucht keinen Scanner.
#   ./bauen.sh                 Zig und Sysroot holt saalburg-test (Cache)
#   ZIG=… SYSROOT=… ./bauen.sh eigene Pfade
# Ergebnis: .bau/app/ (Programm + app.conf)
set -eu
HIER="$(cd "$(dirname "$0")" && pwd)"
ST="${SAALBURG_TEST:-$HIER/../../../saalburg-test/saalburg-test}"
ZIG="${ZIG:-$("$ST" werkzeuge --pfad)}"
SR="${SYSROOT:-$("$ST" sysroot --pfad)}"
BAU="$HIER/.bau"
mkdir -p "$BAU/app"
"$SR/saalburg/wayland-scanner" client-header "$SR/saalburg/protokolle/xdg-shell.xml" "$BAU/xdg-shell-client-protocol.h"
"$SR/saalburg/wayland-scanner" private-code "$SR/saalburg/protokolle/xdg-shell.xml" "$BAU/xdg-shell-protocol.c"
OPT="-target x86_64-linux-musl -O ReleaseSafe -fstrip"
# Ziel, Optimierung und Suchpfade gelten je Modul: vor jedem -M angeben (C-Datei zum Hauptmodul)
"$ZIG" build-exe --name zig-webansicht --cache-dir "$BAU/zig-cache" -femit-bin="$BAU/zig-webansicht" \
  -dynamic -lc -lwayland-client -L "$SR/usr/lib" \
  $OPT -I "$BAU" -isystem "$SR/usr/include" "$BAU/xdg-shell-protocol.c" \
  --dep saalburg_webansicht -Mroot="$HIER/main.zig" \
  $OPT -Msaalburg_webansicht="$HIER/../saalburg_webansicht.zig"
cp "$BAU/zig-webansicht" "$HIER/app.conf" "$BAU/app/"
echo "Fertig: $BAU/app/zig-webansicht ($(wc -c < "$BAU/zig-webansicht") Bytes)"
