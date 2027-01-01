#!/bin/sh
# Die App hat kein eigenes Fenster: Hinweis und Stand, dann auf eine Taste warten
P=$(dirname "$(dirname "$(readlink -f "$0")")")
cat "$P/LIESMICH.txt"
echo
printf 'Eingabetaste schließt das Fenster. '
read -r _
