#!/bin/sh
# Ruft Wine (winebrowser) auf, wenn PlanetCNC eine Webseite oder E-Mail-Adresse öffnen will
# (Hilfe, CNC.Zone, Lizenz …). Apps dürfen unter Saalburg keinen Browser starten, und diese App hat
# kein Internet: Die Adresse kommt in die Zwischenablage (im Browser mit Strg+V einfügen) und
# als Meldung in die Leiste. Wine gibt hier ein Windows-PATH mit, daher feste Pfade.
P=/daten/apps/planetcnc/aktuell
PATH=/usr/local/bin:/usr/bin:/bin
export WINEPREFIX="${WINEPREFIX:-$HOME/prefix}"
u=$(printf '%s' "$1" | tr -d '[:cntrl:]' | cut -c1-160)
case "$u" in
  http://*|https://*|mailto:*) ;;
  *) u="" ;;
esac
if [ -z "$u" ]; then
  echo "Link: keine Webadresse"
  saalburg melden "PlanetCNC" "Wollte etwas öffnen, das keine Webadresse ist." || true
  exit 0
fi
if "$P/wine/usr/bin/wine" "$P/menue/saalburg_ablage.exe" "$u"; then
  echo "Link: $u (Zwischenablage)"
  saalburg melden "PlanetCNC" "Link in der Zwischenablage – im Browser mit Strg+V einfügen: $u" ||
    echo "Link: Meldung fehlgeschlagen (rc=$?)"
else
  echo "Link: $u (Zwischenablage fehlgeschlagen)"
  saalburg melden "PlanetCNC" "Bitte im Browser öffnen: $u" || echo "Link: Meldung fehlgeschlagen (rc=$?)"
fi
