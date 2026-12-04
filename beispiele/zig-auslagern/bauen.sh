#!/bin/sh
# Baut das Beispiel als ein statisches Programm (x86_64-linux-musl, ohne libc-Abhängigkeit):
# dasselbe Programm ist App (ohne Argumente) und Rechenprogramm (Argument „kachel“), das
# Saalburg dem gekoppelten Rechner mitschickt. Statisch läuft es dort unabhängig von dessen
# Saalburg-Version.
#   ./bauen.sh            Zig 0.16 im PATH (oder ZIG=…)
# Ergebnis: .bau/zig-auslagern; als App-Ordner: .bau/app/ (Programm + app.conf)
set -eu
HIER="$(cd "$(dirname "$0")" && pwd)"
ZIG="${ZIG:-zig}"
BAU="$HIER/.bau"
mkdir -p "$BAU/app"
# Ziel, Optimierung und -fstrip gelten je Modul: vor jedem -M angeben
OPT="-target x86_64-linux-musl -O ReleaseFast -fstrip"
"$ZIG" build-exe --name zig-auslagern --cache-dir "$BAU/zig-cache" -femit-bin="$BAU/zig-auslagern" \
  $OPT --dep saalburg_rechnen -Mroot="$HIER/main.zig" \
  $OPT -Msaalburg_rechnen="$HIER/../saalburg_rechnen.zig"
cp "$BAU/zig-auslagern" "$HIER/app.conf" "$BAU/app/"
echo "Fertig: $BAU/app/zig-auslagern ($(wc -c < "$BAU/zig-auslagern") Bytes)"
