#!/bin/sh
# Ruft Wine (winebrowser) auf, wenn PlanetCNC eine Webseite oder E-Mail-Adresse öffnen will
# (Hilfe, CNC.Zone, Lizenz …). Apps dürfen unter Saalburg keinen Browser starten, und diese App hat
# kein Internet: Die Adresse kommt als Meldung, der Nutzer öffnet sie selbst im Browser.
# Wine gibt hier ein Windows-PATH mit, daher feste Pfade.
PATH=/usr/local/bin:/usr/bin:/bin
u=$(printf '%s' "$1" | tr -d '[:cntrl:]' | cut -c1-160)
case "$u" in
  http://*|https://*|mailto:*) ;;
  *) u="(keine Webadresse)" ;;
esac
echo "Link: $u"
saalburg melden "PlanetCNC" "Bitte im Browser öffnen: $u" || echo "Link: Meldung fehlgeschlagen (rc=$?)"
