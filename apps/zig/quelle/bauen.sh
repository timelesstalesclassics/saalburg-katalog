#!/bin/sh
# Baut werkzeug/zig-app (Konsole, MCP-Server, Wahl der Zig-Fassung) aus diesem Ordner.
#   ./bauen.sh          Zig 0.17.1 im PATH oder ZIG=…
#   ./bauen.sh pruefen  baut und vergleicht mit dem Programm im Repo (gleiche Bytes)
set -eu
HIER="$(cd "$(dirname "$0")" && pwd)"
ZIG="${ZIG:-zig}"
[ "$("$ZIG" version)" = 0.17.1 ] || { echo "braucht Zig 0.17.1 (ZIG=…)" >&2; exit 1; }
BAU="$(mktemp -d)"
trap 'rm -rf "$BAU"' EXIT
cd "$HIER"
"$ZIG" fmt --check .
"$ZIG" test main.zig -target x86_64-linux-none -mcpu x86_64_v2 --cache-dir "$BAU/cache"
"$ZIG" build-exe main.zig --name zig-app -target x86_64-linux-none -mcpu x86_64_v2 -O ReleaseSafe \
  -fstrip -fsingle-threaded --cache-dir "$BAU/cache" -femit-bin="$BAU/zig-app"
if [ "${1:-}" = pruefen ]; then
  cmp "$BAU/zig-app" ../werkzeug/zig-app && echo "gleich wie im Repo"
else
  cp "$BAU/zig-app" ../werkzeug/zig-app
  chmod 755 ../werkzeug/zig-app
fi
sha256sum "$BAU/zig-app" | cut -d' ' -f1
wc -c < "$BAU/zig-app"
