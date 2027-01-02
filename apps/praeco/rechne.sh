#!/bin/sh
# Läuft auf dem anderen Saalburg-Rechner (Rechenauftrag, PLATTFORM.md Abschnitt 20):
#   rechne.sh <programm in ki/kern> <modelldatei> <Argumente …>   „@MODELL@“ steht für die Modelldatei
# Ergebnisse nach aus/, alle 2 s die Zahl der fertigen Dateien auf die Standardausgabe.
set -u
programm="$SAALBURG_WERKZEUG_KI/kern/$1"
modell="$SAALBURG_WERKZEUG_KI_DATEN/$2"
shift 2
i=$#
while [ "$i" -gt 0 ]; do
  a=$1; shift
  [ "$a" = @MODELL@ ] && a=$modell
  set -- "$@" "$a"
  i=$((i - 1))
done
mkdir -p aus
( while :; do echo "fertig $(ls aus | grep -cE '[.]wav$|^t_.*[.]txt$')"; sleep 2; done ) &
zaehler=$!
"$programm" "$@" > aus/stdout 2> aus/stderr
code=$?
kill "$zaehler" 2> /dev/null
exit "$code"
