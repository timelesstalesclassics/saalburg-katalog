#!/bin/sh
# PlanetCNC TNG (Windows, 64 Bit) unter Wine auf Saalburg – ohne X11, über winewayland.
# PlanetCNC selbst ist nicht im Paket: Der Nutzer lädt die Zip für Windows 64 Bit von
# planet-cnc.com und legt sie in die Dokumente dieser App; beim nächsten Start wird sie installiert.
# Läuft in der Sandbox der App: Paket nur lesbar, schreiben nur nach $HOME, /tmp, $XDG_RUNTIME_DIR.
# Schickt nie etwas an die Steuerung; Verbindungen baut nur PlanetCNC selbst auf.
P=/daten/apps/planetcnc/aktuell
W=$P/wine/usr
export PATH=$W/bin:/usr/bin:/bin
# libv4l2 für die Kamera (Wine-qcap lädt sie zur Laufzeit); wirkt nur, wenn Saalburg Videogeräte freigibt
export LD_LIBRARY_PATH="$P/lib"
export WINEPREFIX="$HOME/prefix"
export WINEDLLOVERRIDES="mscoree,mshtml=;winemenubuilder.exe=d"
export WINEDEBUG="${WINEDEBUG:-err+all,fixme-all}"
unset DISPLAY
export LANG=de_DE.UTF-8 LC_ALL=de_DE.UTF-8

LOG="$HOME/planetcnc.log"
[ -f "$LOG" ] && mv -f "$LOG" "$HOME/planetcnc.alt.log"
exec >>"$LOG" 2>&1
echo "== Start $(date '+%F %T') – Paket $(sed -n 's/^version *= *//p' "$P/app.conf")"

C="$WINEPREFIX/drive_c"
ZUSTAND="$C/ProgramData/Saalburg/fraese.txt"
PC="$C/PlanetCNC"
D="$HOME/Dokumente"
PY=python-3.12.8-embed-amd64

melden() { saalburg melden "PlanetCNC" "$1" >/dev/null 2>&1 || true; }

# 1. Wine-Präfix beim ersten Start anlegen (auf echter Hardware Sekunden, in QEMU ohne KVM bis 1 min)
if [ ! -f "$WINEPREFIX/system.reg" ]; then
  t=$(date +%s)
  wine wineboot -i
  echo "wineboot rc=$? in $(( $(date +%s) - t )) s"
  wine reg add 'HKCU\Software\Wine\Drivers' /v Graphics /d wayland /f
  wineserver -w
fi

# 1b. Webseiten aus PlanetCNC (Hilfe, CNC.Zone): statt xdg-open (würde einen Browser ohne Netz in
#     dieser App starten) zeigt link.sh die Adresse als Meldung.
if ! grep -q 'link.sh' "$WINEPREFIX/user.reg" 2>/dev/null; then
  wine reg add 'HKCU\Software\Wine\WineBrowser' /v Browsers /d "$P/link.sh" /f
  wine reg add 'HKCU\Software\Wine\WineBrowser' /v Mailers /d "$P/link.sh" /f
  wineserver -w
fi

# 2. Ordner für den Fräsen-Zustand (Expr kann keine Ordner anlegen). Saalburg liest die Datei
#    (unterbrechung_datei): „2“ = Programm läuft, nicht unterbrechen. Die App selbst ändert sie nie.
mkdir -p "$C/ProgramData/Saalburg"
if [ -f "$ZUSTAND" ] && [ "$(head -c 1 "$ZUSTAND")" = "2" ]; then
  echo "Hinweis: fraese.txt = 2 beim Start (letzter Programmlauf nicht sauber beendet)"
  melden "Letzter Start endete während eines Fräsprogramms – bitte die Maschine prüfen."
fi

# 3. PlanetCNC aus einer Zip in den Dokumenten installieren (neueste nach Namen). PlanetCNC liegt
#    danach in C:\PlanetCNC; dort legt es auch seine Profile an. Profile und License.lic aus der
#    Zip ersetzen nie vorhandene.
zip_entpacken() { # $1 zip, $2 Ziel – python3 (zipfile verhindert Pfade außerhalb), sonst unzip
  if command -v python3 >/dev/null 2>&1; then python3 -I -m zipfile -e "$1" "$2"; else unzip -q -o "$1" -d "$2"; fi
}
mkdir -p "$PC"
z=$(ls "$D"/PlanetCNC*.zip "$D"/planetcnc*.zip 2>/dev/null | sort | tail -n 1)
if [ -n "$z" ]; then
  T="$HOME/.planetcnc-neu"
  rm -rf "$T" && mkdir -p "$T"
  exe=""
  zip_entpacken "$z" "$T" && exe=$(find "$T" -maxdepth 3 -type f -name PlanetCNC64.exe | head -n 1)
  q=${exe%/*}
  if [ -n "$exe" ] && [ -f "$q/PlanetCNCCore64.dll" ] && [ -f "$q/PlanetCNCLib64.dll" ] && [ "$(head -c 2 "$exe")" = "MZ" ]; then
    (cd "$q" && find . -type f) | while read -r f; do
      case "$f" in ./Profiles/*|./License.lic) [ -e "$PC/$f" ] && continue ;; esac
      mkdir -p "$PC/${f%/*}" && cp "$q/$f" "$PC/$f.neu" && mv -f "$PC/$f.neu" "$PC/$f"
    done
    mv -f "$z" "$z.installiert"
    echo "PlanetCNC installiert aus ${z##*/}"
    melden "PlanetCNC aus ${z##*/} installiert."
  else
    mv -f "$z" "$z.unbrauchbar"
    echo "${z##*/}: keine PlanetCNC-Zip für Windows 64 Bit"
    melden "${z##*/} enthält kein PlanetCNC für Windows 64 Bit (PlanetCNC64.exe fehlt) – umbenannt in .unbrauchbar."
  fi
  rm -rf "$T"
fi

# Ohne PlanetCNC: Anleitung im Wine-Editor zeigen und beenden (BOM, damit der Editor UTF-8 liest)
if [ ! -f "$PC/PlanetCNC64.exe" ]; then
  { printf '\357\273\277'; printf '%s\r\n' \
    "PlanetCNC ist noch nicht installiert." "" \
    "Diese App bringt Wine und alles Weitere mit, aber nicht PlanetCNC selbst" \
    "(PlanetCNC ist ein Programm von PlanetCNC d.o.o., nicht Teil von Saalburg)." "" \
    "So geht es:" \
    "1. Auf planet-cnc.com die Software „PlanetCNC TNG“ für Windows 64 Bit" \
    "   herunterladen (Zip-Datei, z. B. PlanetCNCW64_2026-08-12.zip)." \
    "2. Die Zip unverändert in die Dokumente dieser App legen" \
    "   (Dateien-App, Windows-Taste+E, Ordner „PlanetCNC“ → Dokumente)." \
    "3. Diesen Editor schließen und PlanetCNC erneut starten." "" \
    "Profil und Lizenz von einem anderen Rechner: den Ordner „Profiles“ (und License.lic)" \
    "als Ordner „PlanetCNC-Import“ in die Dokumente legen – siehe LIESMICH.txt der App."
  } > "$C/PlanetCNC-einrichten.txt"
  melden "PlanetCNC fehlt: Zip von planet-cnc.com in die Dokumente der App legen."
  wine notepad "C:\\PlanetCNC-einrichten.txt"
  wineserver -w
  echo "== Ende $(date '+%F %T'): PlanetCNC nicht installiert"
  exit 0
fi

# 4. Import aus den Dokumenten (Profil, Lizenz – überträgt der Nutzer selbst):
#    Dokumente/PlanetCNC-Import/ (Ordner) oder PlanetCNC-Import.zip mit dem Aufbau des
#    PlanetCNC-Ordners (z. B. Profiles/<Profil>/…). Vorhandene Dateien werden nie überschrieben.
I="$D/PlanetCNC-Import"
if [ -f "$I.zip" ] && [ ! -e "$I" ]; then
  mkdir -p "$I" && zip_entpacken "$I.zip" "$I" && mv -f "$I.zip" "$I.zip.entpackt"
fi
if [ -d "$I" ]; then
  neu=$(cd "$I" && find . -type f | while read -r f; do
      if [ ! -e "$PC/$f" ]; then mkdir -p "$PC/${f%/*}" && cp -p "$f" "$PC/$f" && echo x; fi
    done | wc -l)
  alt=$(cd "$I" && find . -type f | wc -l)
  mv "$I" "$I.uebernommen-$(date +%Y%m%d-%H%M%S)"
  echo "Import: $neu von $alt Dateien übernommen (vorhandene blieben)"
  melden "Import: $neu von $alt Dateien übernommen, vorhandene blieben unverändert."
fi

# 5. Fräsen-Zustand in jedes vorhandene Profil (eigene Datei, sonst nichts am Profil ändern).
#    Beim allerersten Start gibt es noch kein Profil; PlanetCNC legt dann „Default“ an. Den
#    Ordner vorher anlegen, damit Zustand und Python schon beim ersten Start da sind.
ls -d "$PC"/Profiles/*/ >/dev/null 2>&1 || mkdir -p "$PC/Profiles/Default"
for prof in "$PC"/Profiles/*/; do
  [ -d "$prof" ] || continue
  mkdir -p "$prof/Expr"
  cmp -s "$P/Expr_Saalburg.txt" "$prof/Expr/Expr_Saalburg.txt" || cp "$P/Expr_Saalburg.txt" "$prof/Expr/Expr_Saalburg.txt"
done

# 6. Python für jedes Profil dorthin legen, wohin sein Pfad „Python Library“ zeigt. Ohne eigenen
#    Eintrag gilt der Standard dieser PlanetCNC-Version (steht in PlanetCNCLib64.dll, z. B.
#    Python/python-3.12.8-embed-amd64/python312.dll), relativ zum Profilordner. Ein Pfad auf C:
#    wird im Präfix nachgebildet – die Einstellungsdatei selbst bleibt unverändert.
python_nach() { # $1 Zielordner (Unix-Pfad)
  z="$1"
  case "$z" in "$C/windows"|"$C/windows/"*) echo "Python: Ziel $z abgelehnt (Windows-Ordner)"; return 1 ;; esac
  if [ -d "$z" ] && [ -n "$(ls -A "$z")" ] && [ ! -f "$z/python312.dll" ]; then
    echo "Python: $z ist belegt und enthält kein python312.dll – nichts geändert"; return 1
  fi
  mkdir -p "$z" || return 1
  for q in "$P/python/$PY"/*; do
    f=${q##*/}
    cmp -s "$q" "$z/$f" || { cp "$q" "$z/$f.neu" && mv -f "$z/$f.neu" "$z/$f"; }
  done
}
std=$(grep -a -o -E 'Python/python-3[0-9.]+-embed-amd64/python3[0-9]+\.dll' "$PC/PlanetCNCLib64.dll" 2>/dev/null | head -n 1)
[ -n "$std" ] || std="Python/$PY/python312.dll"
for prof in "$PC"/Profiles/*/; do
  [ -d "$prof" ] || continue
  name=${prof%/}; name=${name##*/}
  lib=$(grep -a -o -i -E '([A-Za-z]:)?[^"<>=]*python3[0-9]*\.dll' "$prof/Settings.settings" 2>/dev/null | head -n 1)
  [ -n "$lib" ] || lib="$std"
  lib=$(printf '%s' "$lib" | tr '\\' '/')
  case "$lib" in
    [Cc]:/*) ziel="$C${lib#??}" ;;
    [A-Za-z]:/*) echo "Python: Profil $name zeigt auf Laufwerk ${lib%%:*}:"
                 melden "Profil $name: Python-Pfad liegt auf Laufwerk ${lib%%:*}: – bitte auf C:\\PlanetCNC\\Profiles\\$name\\Python\\$PY\\python312.dll ändern."
                 continue ;;
    /*) ziel="$C$lib" ;;
    *) ziel="$prof$lib" ;;
  esac
  if [ "$(printf '%s' "${ziel##*/}" | tr 'A-Z' 'a-z')" != python312.dll ]; then
    echo "Python: Profil $name erwartet ${ziel##*/}, mitgeliefert ist python312.dll"
    melden "Profil $name: PlanetCNC erwartet ${ziel##*/}; mitgeliefert ist Python 3.12 (python312.dll)."
    continue
  fi
  python_nach "${ziel%/*}" && echo "Python für Profil $name: ${ziel%/*}"
done

# 7. „Dokumente“ von Windows = Dokumente der App (G-Code öffnen/speichern über den Dateidienst)
U="$C/users/$USER"
if [ -d "$U/Documents" ] && [ ! -L "$U/Documents" ] && [ -z "$(ls -A "$U/Documents" 2>/dev/null)" ]; then
  rmdir "$U/Documents" && ln -s "$D" "$U/Documents"
fi

# 8. Starten. Saalburg schließt mit xdg_toplevel.close (= WM_CLOSE, #OnShutdown läuft) und
#    gibt dafür schliessen_frist Sekunden. Kommt trotzdem SIGTERM, zuerst freundlich beenden.
cd "$PC" || exit 1
# Über saalburg_start.exe: hängt die Aufklapp-Menüs von PlanetCNC an das Hauptfenster (sonst
# macht winewayland sie zu eigenen Fenstern an falscher Stelle); wartet auf PlanetCNC.
if [ -f "$P/menue/saalburg_start.exe" ]; then
  wine "$P/menue/saalburg_start.exe" "C:\\PlanetCNC\\PlanetCNC64.exe" &
else
  wine "C:\\PlanetCNC\\PlanetCNC64.exe" &
fi
KIND=$!
freundlich() {
  echo "Signal erhalten: PlanetCNC freundlich beenden (WM_CLOSE)"
  wine taskkill /im PlanetCNC64.exe
  i=0; while kill -0 "$KIND" 2>/dev/null && [ $i -lt 20 ]; do sleep 1; i=$((i + 1)); done
}
trap freundlich TERM HUP INT
rc=0
while kill -0 "$KIND" 2>/dev/null; do wait "$KIND"; rc=$?; done
wineserver -w
echo "== Ende $(date '+%F %T') rc=$rc, fraese.txt=$(cat "$ZUSTAND" 2>/dev/null || echo fehlt)"
exit $rc
