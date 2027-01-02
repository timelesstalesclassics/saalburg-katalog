#!/bin/sh
# Läuft als Rechenauftrag auf dem anderen Rechner; den Aufruf schreibt Pictor (src/fern.zig).
# Zwischenspeicher nach /tmp: im Arbeitsordner kämen sie als Ergebnis mit zurück
export XDG_CACHE_HOME=/tmp/cache MESA_SHADER_CACHE_DIR=/tmp/cache/mesa
mkdir -p "$MESA_SHADER_CACHE_DIR"
exec /bin/sh ./aufruf.sh
