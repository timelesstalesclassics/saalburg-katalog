#!/usr/bin/env python3
"""Baut aus apps/<kennung>/ signierte App-Pakete (.osapp) und den signierten
Katalog (katalog.osk) für den App-Store von Saalburg.

  python3 werkzeug/katalog_bauen.py <ausgabe-ordner>

Der geheime Schlüssel kommt aus der Umgebungsvariable OSAPP_SCHLUESSEL (eine
Zeile „ed25519-geheim <64 Hex> <name>“, auf GitHub als Secret hinterlegt).
Formate wie apps/app/paket.zig und apps/app/store.zig im OS:

  Paket:   OSAPP1 / schluessel / signatur (Ed25519 über "OSAPP1-SIGNATUR\\0" + SHA-256 des tar)
  Katalog: OSKAT1 / schluessel / signatur (Ed25519 über "OSKAT1-SIGNATUR\\0" + SHA-256 des Inhalts)

Das tar enthält nur Dateien und Ordner (ustar, Besitzer 0, Zeit 0, sortiert):
gleicher Inhalt ergibt dasselbe Paket.

Kategorie (Pflicht im Katalog, prüfen auch --pruefen): app.conf „kategorie“ mit genau einem
Namen aus KATEGORIEN – Saalburg ordnet danach Übersicht, Einstellungen und App-Store (fehlt sie
auf dem Gerät oder ist sie unbekannt, steht die App unter „Sonstiges“). „Claude-Werkzeuge“ nur
mit werkzeug = ja (keine Kachel in der Übersicht).

Für die Store-Seite (nicht im Paket) aus store/<kennung>/:
  info.conf   kategorie = Büro (wie in app.conf, sonst Fehler), empfohlen = ja
  text.txt    lange Beschreibung (höchstens 1200 Zeichen)
  *.png       Bildschirmfotos (höchstens 4, je höchstens 2 MB), alphabetisch
Dazu kommt die app.conf als Base64 in den Katalog (Symbol, Farbe, Rechte, Mindestversion).

Große Pakete und Werkzeug-Apps (ab Saalburg mit Paketformat OSAPP2):

  apps/<kennung>/entpacken.conf   Archive, die beim Bauen geprüft und ins Paket entpackt
                                  werden (statt sie in Git abzulegen bzw. beim ersten Start
                                  in $HOME zu entpacken), je Zeile:
      entpacken = <datei im App-Ordner oder https-Adresse> sha256=<hex> [aus=<ordner im archiv>] [nach=<ordner im paket>]
  Paket über 90 MB (tar) oder über 20 000 Einträge  → OSAPP2: tar mit zstd komprimiert,
      Kopf mit SHA-256 und Größe des tar; signiert wird SHA-256(komprimiert) ‖ SHA-256(tar) ‖
      Größe (u64 LE) mit Vorsatz "OSAPP2-SIGNATUR\\0". Braucht `saalburg` ≥ OSAPP2_AB.
  Paket über 90 MB oder Werkzeug-App (werkzeug = ja) → Release-Anhang statt Zweig
      veroeffentlicht (Tag <kennung>-<version>, unveränderlich); der Katalog führt Adresse,
      Größe und SHA-256 wie sonst. Liste aller Anhänge: anhaenge.txt im Zweig veroeffentlicht.
  werkzeuge = zig, wine =11.0-1   Version, die eine App bindet (=), bleibt im Katalog als
      weitere app-Zeile erreichbar (ältere Saalburg-Versionen sehen nur die neueste).
  Werkzeug-Apps: Namen im Paket auch mit „@“ (npm), ab saalburg = 202611271230.
  apps/<kennung>/quelltext.conf   datei = <pfad> https://… sha256=<hex> [spiegel=https://…] je Datei – Quell-Archiv
      (fremde Software mit Copyleft-Lizenz), geprüft und als weiterer Anhang ins Release
      <kennung>-<version> gelegt (<kennung>-<version>-quelltext.tar.xz, mit QUELLEN.md). Werkzeug-Apps
      und Apps, die fremde Software mitbringen (z. B. vm-laeufer mit eigenem QEMU): das Paket einer
      App mit quelltext.conf liegt immer als Release-Anhang (braucht saalburg ≥ OSAPP2_AB).

  Archive über 90 MB (GitHub nimmt höchstens 100 MB je Datei): in Teilen <archiv>.1 … <archiv>.N
      im App-Ordner, Zeile „entpacken = <archiv> sha256=<hex des ganzen Archivs> teile=N“.

Laufzeiten (art = laufzeit, PLATTFORM.md Abschnitt 21): Engines, die Apps nutzen, statt selbst zu
starten – heute nur die Browser-Engine „chromium“ (Kennung reserviert, nur vom Herausgeber
gebaut, mit QUELLEN.txt, LIZENZEN/ und entpacken.conf). Eine Laufzeit hat nur kennung, version,
name, beschreibung, symbol, farbe, art, kategorie (= System) und saalburg, keine Rechte und keinen
Start; sie liegt immer als Release-Anhang. Web-Apps brauchen chromium automatisch, wahlweise mit
Mindestversion „laufzeit = chromium >=<version>“ (ab LAUFZEIT_AB).

  python3 werkzeug/katalog_bauen.py <ausgabe-ordner> [--bisher <anhaenge.txt>]
  python3 werkzeug/katalog_bauen.py --paket <app-ordner> <ziel.osapp>   ein Paket (Tests)
  python3 werkzeug/katalog_bauen.py --quelltext <app-ordner> <ziel.tar.xz>   nur das Quell-Archiv (Tests)
  python3 werkzeug/katalog_bauen.py --pruefen
"""
import base64
import io
import shutil
import hashlib
import os
import re
import struct
import sys
import tarfile
import tempfile
import time
import urllib.request

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat

WURZEL = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BEKANNT = {"kennung", "version", "beschreibung", "name", "symbol", "farbe", "art", "start", "url", "reihe",
           "netzwerk", "gpu", "ton", "ram_max", "ordner", "steuerung", "verbindung",
           "hintergrund", "kategorie", "saalburg",
           # wie BEKANNT in Saalburgs app.conf-Leser (Werte prüft Saalburg beim Installieren)
           "angleichen", "drucken", "fernzugriff", "fernzugriff_sicher", "netz_ziele", "netzlaufwerk", "kvm", "kamera", "laeufer",
           "schliessen_frist"}
# Längste Werte in der app.conf in BYTES (UTF-8), wie Saalburg sie beim Installieren zählt: Umlaute,
# „ “ und – brauchen 2 bis 3 Bytes. Der Store-Text (store/<kennung>/text.txt) zählt dagegen hier
# wie dort in Zeichen
BYTES_MAX = {"beschreibung": 200, "name": 39, "symbol": 7, "url": 255, "start": 255, "verbindung": 255,
             "dienst": 255, "fernzugriff": 255, "fernzugriff_sicher": 255, "netz_ziele": 255,
             "netz_eingang": 255, "netz_internet": 255, "netzlaufwerk": 95, "modelle": 255}
NAME_RE = re.compile(r"^[a-z0-9-]{1,31}$")
VERSION_RE = re.compile(r"^[0-9][0-9a-z.-]{0,30}$")
PFAD_RE = re.compile(r"^[A-Za-z0-9._+-]+$")
# Werkzeug-Apps dürfen auch „@“ in Namen haben (npm: node_modules/@npmcli/…), wie Saalburg selbst
# ab 202611271230 (PLATTFORM.md, Versionstabelle)
PFAD_WERKZEUG_RE = re.compile(r"^[A-Za-z0-9._+@-]+$")
AT_AB = 202611271230
NAMEN_TEXT = "nur Buchstaben, Ziffern, . _ - +; in Werkzeug-Apps mit saalburg ≥ 202611271230 auch @"
WERKZEUG_RE = re.compile(r"^([a-z0-9-]{1,31})\s*(?:(>=|=)\s*([0-9][0-9a-z.-]{0,30}))?$")
# Werkzeug-Apps und Werkzeuge anderer Apps (ab Saalburg 202611261611, PLATTFORM.md Abschnitt 19)
BEKANNT |= {"werkzeug", "werkzeuge"}
# Speicherbereich (ab Saalburg 202611270915) und „nicht unterbrechen“ (ab 202611301537), PLATTFORM.md
# Abschnitte 4 und 8
BEKANNT |= {"ram_mindestens", "ram_empfehlung", "ram_hoechstens", "unterbrechung_sperren", "unterbrechung_datei"}
RAM_AB = 202611270915
# Feste Kategorien (Saalburg: Übersicht, Einstellungen → Apps & Rechte, App-Store; PLATTFORM.md)
KATEGORIEN = ("Büro", "Kommunikation", "Medien", "Einkaufen", "Spiele", "Werkstatt", "Entwicklung", "System", "Claude-Werkzeuge")
UNTERBRECHUNG_AB = 202611301537
# Rechenaufträge für Apps (PLATTFORM.md Abschnitt 20): app.conf auslagern = ja.
# Ab dieser Version (gesetzt beim Veröffentlichen des System-Updates die Nummer aus PLATTFORM.md Abschnitt 13
# eintragen; bis dahin lehnt der Bau Apps mit auslagern = ja ab (kein System kennt es)
AUSLAGERN_AB = 202612041146
BEKANNT |= {"auslagern"}
# Webansicht für native Apps (PLATTFORM.md Abschnitt 22): app.conf webansicht = ja, nur art = programm.
# Beim Veröffentlichen des System-Updates die Nummer eintragen, die in PLATTFORM.md statt
# NEUE_VERSION steht; bis dahin lehnt der Bau Apps mit webansicht = ja ab (kein System kennt es)
WEBANSICHT_AB = 202612141952
BEKANNT |= {"webansicht"}
# Schlüsseldienst für Programme mit eigenem Chromium (PLATTFORM.md Abschnitt 10): app.conf
# schluesseldienst = ja, nur art = programm. Beim Veröffentlichen des System-Updates die Nummer
# eintragen, die in PLATTFORM.md statt NEUE_VERSION steht; bis dahin lehnt der Bau die Angabe ab
SCHLUESSELDIENST_AB = 202612240615
BEKANNT |= {"schluesseldienst"}
UNTERBRECHUNG_DATEI_RE = re.compile(r"^[A-Za-z0-9._/-]{1,127}$")
# Laufzeiten (art = laufzeit, PLATTFORM.md Abschnitt 21): reservierte Kennung → App-Arten, die sie
# automatisch brauchen. Ab LAUFZEIT_AB (beim Veröffentlichen des System-Updates die Nummer aus
# PLATTFORM.md Abschnitt 13 eintragen); bis dahin lehnt der Bau Laufzeiten und „laufzeit =“ ab
LAUFZEITEN = {"chromium": ("web",)}

# Kennungen der mit Saalburg gelieferten Programme (PLATTFORM.md Abschnitt 2). Das System hat
# daneben einzelne mitgelieferte Web-Apps; welche, zeigt /usr/share/osproto/apps/ auf dem Gerät –
# saalburg-test meldet eine solche Kennung beim Installieren („gehört einer mitgelieferten App“)
MITGELIEFERT = {"terminal", "claude", "claudedesktop", "systemmonitor", "appstore", "einstellungen",
                "dateien", "testplatz"}
LAUFZEIT_AB = 202612052325
LAUFZEIT_ERLAUBT = {"kennung", "version", "name", "beschreibung", "symbol", "farbe", "art", "kategorie", "saalburg"}
LAUFZEIT_RE = re.compile(r"^([a-z0-9-]{1,31})(?:\s*>=\s*([0-9][0-9a-z.-]{0,30}))?$")
BEKANNT |= {"laufzeit"}
# App-Dienst und Netz-Raum mit Eingang/Internet nach Namen (PLATTFORM.md Abschnitte 8 und 16)
BEKANNT |= {"dienst", "netz_eingang", "netz_internet"}
# Mindestversion dafür: beim Veröffentlichen des System-Updates eintragen (NEUE_VERSION); bis dahin
# prüft der Katalog nur die Werte
DIENST_AB = 202612191946
# Modelle einer Werkzeug-App (PLATTFORM.md Abschnitt 19): app.conf modelle = <Adressen> und die Liste
# modelle.conf im Paket. Beim Veröffentlichen des System-Updates die Nummer eintragen
BEKANNT |= {"modelle"}
MODELLE_AB = 202701012234
MODELL_PFLICHT = ("titel", "datei", "adresse", "groesse", "sha256", "lizenz")
EINGANG_RE = re.compile(r"^[a-z0-9-]{1,23}:(tcp|udp):[0-9]{4,5}( \([^()|]{1,58}\))?$")
HOSTNAME_RE = re.compile(r"^(?=.{3,63}(:|$))[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z0-9-]*[a-z][a-z0-9-]*(:[0-9]{1,5})?$")

# Saalburg-Version, ab der OSAPP2 (komprimierte Pakete) und werkzeug/werkzeuge gelten
# (Versionstabelle in PLATTFORM.md)
OSAPP2_AB = 202611261611
# OSAPP1 bleibt für alles, was ältere Saalburg-Versionen lesen können und was als eine
# Datei in Git passt; erst darüber (oder über 20 000 Einträge) wird komprimiert
TAR_GRENZE = 90 * 1024 * 1024
EINTRAEGE_ALT = 20000
EINTRAEGE_MAX = 100000
ENTPACKT_MAX = 4 * 1024 * 1024 * 1024
# Dateien im Zweig veroeffentlicht: GitHub nimmt höchstens 100 MB je Datei
GIT_GRENZE = 90 * 1024 * 1024
ANHANG_MAX = 2 * 1024 * 1024 * 1024
ZSTD_STUFE = 19


def fehler(text):
    print("FEHLER:", text, file=sys.stderr)
    sys.exit(1)


# --- Saalburg-Aussehen: aussehen.css darf nur Saalburgs Variablen verwenden ---
# Farben und Schriften stehen zentral in saalburg.css (im System) als
# var(--saalburg-…). Eine App ordnet nur ihre eigenen Elemente zu; eigene
# Farbwerte und Schriften würden Saalburgs Aussehen unterlaufen.
FARBNAMEN = set("""aliceblue antiquewhite aqua aquamarine azure beige bisque black blanchedalmond blue
blueviolet brown burlywood cadetblue chartreuse chocolate coral cornflowerblue cornsilk crimson cyan
darkblue darkcyan darkgoldenrod darkgray darkgreen darkgrey darkkhaki darkmagenta darkolivegreen
darkorange darkorchid darkred darksalmon darkseagreen darkslateblue darkslategray darkslategrey
darkturquoise darkviolet deeppink deepskyblue dimgray dimgrey dodgerblue firebrick floralwhite
forestgreen fuchsia gainsboro ghostwhite gold goldenrod gray green greenyellow grey honeydew hotpink
indianred indigo ivory khaki lavender lavenderblush lawngreen lemonchiffon lightblue lightcoral
lightcyan lightgoldenrodyellow lightgray lightgreen lightgrey lightpink lightsalmon lightseagreen
lightskyblue lightslategray lightslategrey lightsteelblue lightyellow lime limegreen linen magenta
maroon mediumaquamarine mediumblue mediumorchid mediumpurple mediumseagreen mediumslateblue
mediumspringgreen mediumturquoise mediumvioletred midnightblue mintcream mistyrose moccasin
navajowhite navy oldlace olive olivedrab orange orangered orchid palegoldenrod palegreen
paleturquoise palevioletred papayawhip peachpuff peru pink plum powderblue purple rebeccapurple red
rosybrown royalblue saddlebrown salmon sandybrown seagreen seashell sienna silver skyblue slateblue
slategray slategrey snow springgreen steelblue tan teal thistle tomato turquoise violet wheat white
whitesmoke yellow yellowgreen canvas canvastext linktext visitedtext activetext buttonface
buttontext buttonborder field fieldtext highlight highlighttext selecteditem selecteditemtext mark
marktext graytext accentcolor accentcolortext""".split())
FARBFUNKTIONEN = re.compile(r"\b(rgba?|hsla?|hwb|lab|lch|oklab|oklch|color|light-dark)\s*\(", re.I)
HEXFARBE = re.compile(r"#[0-9a-fA-F]{3,8}\b")
SCHRIFT_GENERISCH = {"serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui", "ui-serif",
                     "ui-sans-serif", "ui-monospace", "ui-rounded", "math", "emoji", "fangsong",
                     "inherit", "initial", "unset", "revert"}
DEKLARATION = re.compile(r"([-\w]+)\s*:\s*([^;{}]*?)\s*(?=[;}])")


def aussehen_pruefen(pfad):
    """Fehlerliste (Zeile, Grund) für ein aussehen.css"""
    roh = open(pfad, encoding="utf-8").read()
    # Kommentare entfernen, Zeilenumbrüche behalten (für die Zeilennummern)
    text = re.sub(r"/\*.*?\*/", lambda m: "\n" * m.group(0).count("\n"), roh, flags=re.S)
    funde = []

    def zeile(pos):
        return text.count("\n", 0, pos) + 1

    for m in re.finditer(r"@(font-face|import)\b", text, re.I):
        funde.append((zeile(m.start()), f"@{m.group(1)} ist nicht erlaubt (Schriften und Stile kommen von Saalburg)"))
    tiefe = 0
    for i, z in enumerate(text):
        if z == "{":
            tiefe += 1
        elif z == "}":
            tiefe -= 1
    if tiefe != 0:
        funde.append((1, "Klammern { } stimmen nicht"))
    for m in DEKLARATION.finditer(text):
        # Nur Deklarationen in einem Block (davor ein „{“ oder „;“, kein Selektor)
        vorher = text[:m.start()].rstrip()
        if not vorher or vorher[-1] not in "{;":
            continue
        name, wert = m.group(1).lower(), m.group(2)
        ohne_var = re.sub(r"var\(\s*--saalburg-[-\w]*\s*(,[^()]*(\([^()]*\))?[^()]*)?\)", "", wert)
        nr = zeile(m.start())
        if re.search(r"var\(\s*--(?!saalburg-)", wert):
            # Variablen der Seite selbst sind erlaubt, aber keine eigenen Werte darin
            pass
        if HEXFARBE.search(ohne_var):
            funde.append((nr, f"{name}: eigener Farbwert {HEXFARBE.search(ohne_var).group(0)} – nur var(--saalburg-…)"))
        f = FARBFUNKTIONEN.search(ohne_var)
        if f:
            funde.append((nr, f"{name}: eigene Farbe {f.group(1)}(…) – nur var(--saalburg-…)"))
        for w in re.findall(r"[A-Za-z][-A-Za-z]*", re.sub(r"var\([^()]*\)", "", ohne_var)):
            if w.lower() in FARBNAMEN:
                funde.append((nr, f"{name}: Farbname „{w}“ – nur var(--saalburg-…), transparent, currentColor"))
                break
        if name in ("font-family", "font"):
            rest = ohne_var
            if '"' in rest or "'" in rest:
                funde.append((nr, f"{name}: eigene Schrift ({rest.strip()}) – nur var(--saalburg-schrift-…)"))
            elif name == "font-family":
                for teil in [t.strip().lower() for t in rest.split(",") if t.strip()]:
                    if teil not in SCHRIFT_GENERISCH and not teil.startswith("!important"):
                        funde.append((nr, f"font-family: eigene Schrift „{teil}“ – nur var(--saalburg-schrift-…)"))
                        break
            elif name == "font" and rest.strip() and rest.strip().lower() not in SCHRIFT_GENERISCH:
                funde.append((nr, "font: Kurzform mit eigener Schrift – font-family: var(--saalburg-schrift-…) verwenden"))
    return funde


def aussehen_aller(apps):
    """Alle apps/*/aussehen.css prüfen; True, wenn alles passt"""
    gut = True
    for kennung in sorted(os.listdir(apps)):
        pfad = os.path.join(apps, kennung, "aussehen.css")
        if not os.path.isfile(pfad):
            continue
        for nr, grund in aussehen_pruefen(pfad):
            print(f"FEHLER: apps/{kennung}/aussehen.css Zeile {nr}: {grund}", file=sys.stderr)
            gut = False
    return gut


def conf_lesen(text, ordnername):
    werte = {}
    for nr, roh in enumerate(text.splitlines(), 1):
        z = roh.strip()
        if not z or z.startswith("#"):
            continue
        if "=" not in z:
            fehler(f"{ordnername}/app.conf Zeile {nr}: ohne „=“")
        k, w = (t.strip() for t in z.split("=", 1))
        if k not in BEKANNT:
            fehler(f"{ordnername}/app.conf: unbekannte Angabe {k}")
        if k in werte:
            fehler(f"{ordnername}/app.conf: {k} doppelt")
        if "|" in w or "\n" in w:
            fehler(f"{ordnername}/app.conf: „|“ nicht erlaubt ({k})")
        werte[k] = w
    if werte.get("kennung") != ordnername or not NAME_RE.match(ordnername):
        fehler(f"{ordnername}: kennung muss dem Ordnernamen entsprechen")
    if ordnername == "browser":
        fehler("browser: Kennung ist für den mitgelieferten Browser von Saalburg reserviert")
    elif ordnername in MITGELIEFERT:
        fehler(f"{ordnername}: Kennung gehört einer mit Saalburg gelieferten App (PLATTFORM.md Abschnitt 2) – eigene Kennung wählen")
    laufzeit_pruefen(werte, ordnername)
    if not VERSION_RE.match(werte.get("version", "")):
        fehler(f"{ordnername}: version fehlt oder ungültig")
    for k, hoechstens in BYTES_MAX.items():
        n = len(werte.get(k, "").encode())
        if n > hoechstens:
            fehler(f"{ordnername}: {k} hat {n} Bytes, höchstens {hoechstens} (UTF-8, Umlaute zählen doppelt; "
                   "Saalburg lehnt die App sonst beim Installieren ab)")
    if len(text.encode()) > 4000:
        fehler(f"{ordnername}: app.conf größer als 4000 Bytes")
    if "saalburg" in werte and not re.match(r"^[0-9]{12}$", werte["saalburg"]):
        fehler(f"{ordnername}: saalburg = JJJJMMTTHHMM (Mindestversion; „{werte['saalburg']}“ – Nummer aus PLATTFORM.md eintragen)")
    # Virtuelle Maschinen (KVM): ja/nein, nie mit LAN-Zielen (Saalburg prüft beim Installieren ebenso)
    if werte.get("kvm", "nein") not in ("ja", "nein"):
        fehler(f"{ordnername}: kvm = ja oder nein")
    if werte.get("kamera", "nein") not in ("ja", "nein"):
        fehler(f"{ordnername}: kamera = ja oder nein")
    if werte.get("webansicht", "nein") not in ("ja", "nein"):
        fehler(f"{ordnername}: webansicht = ja oder nein")
    if werte.get("webansicht") == "ja":
        if werte.get("art", "terminal") != "programm":
            fehler(f"{ordnername}: webansicht = ja nur bei art = programm")
        if saalburg_von(werte) < WEBANSICHT_AB:
            fehler(f"{ordnername}: webansicht = ja braucht saalburg = {WEBANSICHT_AB} (oder neuer, PLATTFORM.md Abschnitt 22)")
    if werte.get("schluesseldienst", "nein") not in ("ja", "nein"):
        fehler(f"{ordnername}: schluesseldienst = ja oder nein")
    if werte.get("schluesseldienst") == "ja" and werte.get("art", "terminal") != "programm":
        fehler(f"{ordnername}: schluesseldienst = ja nur bei art = programm (Web-Apps haben ihn immer)")
    if werte.get("schluesseldienst") == "ja" and saalburg_von(werte) < SCHLUESSELDIENST_AB:
        fehler(f"{ordnername}: schluesseldienst = ja braucht saalburg = {SCHLUESSELDIENST_AB} (oder neuer, PLATTFORM.md Abschnitt 10)"
               if SCHLUESSELDIENST_AB < 999999999999 else f"{ordnername}: schluesseldienst = ja: das System-Update dafür ist noch nicht veröffentlicht")
    # Rechenaufträge für Apps: ja/nein, erst ab der Version, die es kennt (ältere lehnen die Angabe ab)
    if werte.get("auslagern", "nein") not in ("ja", "nein"):
        fehler(f"{ordnername}: auslagern = ja oder nein")
    if werte.get("auslagern") == "ja" and saalburg_von(werte) < AUSLAGERN_AB:
        fehler(f"{ordnername}: auslagern = ja braucht saalburg = {AUSLAGERN_AB} (oder neuer, PLATTFORM.md Abschnitt 20)"
               if AUSLAGERN_AB < 999999999999 else f"{ordnername}: auslagern = ja: das System-Update dafür ist noch nicht veröffentlicht")
    if werte.get("kvm") == "ja" and (werte.get("netzwerk", "").startswith("lan:") or "netz_ziele" in werte):
        fehler(f"{ordnername}: kvm = ja geht nicht mit LAN-Zielen (netzwerk = lan:…, netz_ziele)")
    # Schließ-Frist: Sekunden 1–120 (wie Saalburg beim Installieren prüft)
    if "schliessen_frist" in werte:
        zahl = werte["schliessen_frist"].rstrip("sS ")
        if not zahl.isdigit() or not 1 <= int(zahl) <= 120:
            fehler(f"{ordnername}: schliessen_frist = Sekunden (1–120)")
    # Läufer-Apps (laufen nur mit Freigabe am Bildschirm, ohne Fenster): wie Saalburg prüft
    if werte.get("laeufer", "nein") not in ("ja", "nein"):
        fehler(f"{ordnername}: laeufer = ja oder nein")
    if werte.get("laeufer") == "ja":
        if werte.get("art", "terminal") != "terminal":
            fehler(f"{ordnername}: laeufer = ja nur mit art = terminal")
        for k in ("steuerung", "verbindung", "fernzugriff", "fernzugriff_sicher", "ordner", "netzlaufwerk"):
            if k in werte and not (k == "steuerung" and werte[k] == "nein"):
                fehler(f"{ordnername}: laeufer = ja geht nicht mit {k}")
    # App-Dienst, Eingang aus dem Heimnetz, Internet nach Namen (wie Saalburg prüft)
    if "dienst" in werte:
        if werte.get("art", "terminal") not in ("terminal", "programm"):
            fehler(f"{ordnername}: dienst nur mit art = terminal oder programm")
        if werte.get("laeufer") == "ja":
            fehler(f"{ordnername}: dienst geht nicht mit laeufer = ja")
        if len(werte.get("kennung", "")) > 24:
            fehler(f"{ordnername}: dienst: Kennung höchstens 24 Zeichen")
        if not werte["dienst"]:
            fehler(f"{ordnername}: dienst = <Befehl> (höchstens 255 Bytes)")
    if "netz_eingang" in werte:
        teile = [t.strip() for t in werte["netz_eingang"].split(",")]
        gesehen = set()
        for t in teile:
            m = EINGANG_RE.match(t)
            port = int(t.split(":")[2].split(" ")[0]) if m else 0
            if not m or not 1024 < port <= 65535 or port in (8443, 47800, 47801) or (m.group(1), port) in gesehen:
                fehler(f"{ordnername}: netz_eingang = name:tcp|udp:port (Beschreibung), Port 1025–65535 (nicht 8443, 47800, 47801), je einmal")
            elif m:
                gesehen.add((m.group(1), port))
        if len(teile) > 4:
            fehler(f"{ordnername}: netz_eingang: höchstens 4")
    if "netz_internet" in werte:
        teile = [t.strip().lower() for t in werte["netz_internet"].split(",")]
        if len(teile) > 8 or any(not HOSTNAME_RE.match(t) or (":" in t and not 0 < int(t.rsplit(":", 1)[1]) <= 65535) for t in teile):
            fehler(f"{ordnername}: netz_internet = Namen wie api.example.com oder api.example.com:8443 (keine IP-Adressen, höchstens 8)")
    for k in ("netz_eingang", "netz_internet"):
        if k in werte and (werte.get("netzwerk") == "ja" or werte.get("kvm") == "ja"):
            fehler(f"{ordnername}: {k} geht nicht mit netzwerk = ja oder kvm = ja")
    for k in ("dienst", "netz_eingang", "netz_internet"):
        if k in werte and DIENST_AB and saalburg_von(werte) < DIENST_AB:
            fehler(f"{ordnername}: {k} braucht saalburg = {DIENST_AB} (oder neuer)")
    # Speicherbereich: Angaben wie ram_max (Zahl mit M/G), nur mit passender Mindestversion
    for k in ("ram_mindestens", "ram_empfehlung", "ram_hoechstens"):
        if k in werte:
            if not re.match(r"^[0-9]+[MG]$", werte[k]):
                fehler(f"{ordnername}: {k} = <Zahl>M oder <Zahl>G")
            if saalburg_von(werte) < RAM_AB:
                fehler(f"{ordnername}: {k} braucht saalburg = {RAM_AB} (oder neuer)")
    # „Nicht unterbrechen“ (wie Saalburg prüft): ja|nein, Datei relativ zu $HOME, nicht mit laeufer
    if werte.get("unterbrechung_sperren", "nein") not in ("ja", "nein"):
        fehler(f"{ordnername}: unterbrechung_sperren = ja oder nein")
    if "unterbrechung_datei" in werte:
        d = werte["unterbrechung_datei"]
        if (werte.get("unterbrechung_sperren") != "ja" or not UNTERBRECHUNG_DATEI_RE.match(d)
                or d.startswith("/") or ".." in d.split("/")):
            fehler(f"{ordnername}: unterbrechung_datei = <Pfad relativ zu $HOME> (A–Z a–z 0–9 . _ - /, "
                   f"ohne „..“, höchstens 127 Zeichen; nur mit unterbrechung_sperren = ja)")
    if werte.get("unterbrechung_sperren") == "ja":
        if werte.get("laeufer") == "ja":
            fehler(f"{ordnername}: unterbrechung_sperren geht nicht mit laeufer = ja")
        if saalburg_von(werte) < UNTERBRECHUNG_AB:
            fehler(f"{ordnername}: unterbrechung_sperren braucht saalburg = {UNTERBRECHUNG_AB} (oder neuer)")
    # Werkzeuge (wie Saalburg prüft): werkzeug = ja|nein, werkzeuge = zig, wine =11.0-1, bau >=2
    if werte.get("werkzeug", "nein") not in ("ja", "nein"):
        fehler(f"{ordnername}: werkzeug = ja oder nein")
    if "werkzeuge" in werte:
        werkzeuge_lesen(werte["werkzeuge"], ordnername)
    if ("werkzeuge" in werte or werte.get("werkzeug") == "ja") and saalburg_von(werte) < OSAPP2_AB:
        fehler(f"{ordnername}: werkzeug/werkzeuge brauchen saalburg = {OSAPP2_AB} (oder neuer)")
    return werte


def laufzeit_pruefen(werte, ordnername):
    """art = laufzeit (reservierte Kennung, keine Rechte, kein Start) und laufzeit = … (Web-Apps),
    wie Saalburg beim Installieren prüft; beides erst ab LAUFZEIT_AB"""
    art = werte.get("art", "terminal")
    noch_nicht = LAUFZEIT_AB >= 999999999999
    if ordnername in LAUFZEITEN and art != "laufzeit":
        fehler(f"{ordnername}: Kennung ist für die Laufzeit reserviert (art = laufzeit)")
    if art == "laufzeit":
        if ordnername not in LAUFZEITEN:
            fehler(f"{ordnername}: art = laufzeit nur für bekannte Laufzeiten ({', '.join(LAUFZEITEN)})")
        zu_viel = sorted(set(werte) - LAUFZEIT_ERLAUBT)
        if zu_viel:
            fehler(f"{ordnername}: art = laufzeit: {', '.join(zu_viel)} geht nicht (keine eigenen Rechte, kein Start)")
        if werte.get("kategorie") != "System":
            fehler(f"{ordnername}: art = laufzeit braucht kategorie = System")
        if noch_nicht or saalburg_von(werte) < LAUFZEIT_AB:
            fehler(f"{ordnername}: art = laufzeit: das System-Update dafür ist noch nicht veröffentlicht" if noch_nicht
                   else f"{ordnername}: art = laufzeit braucht saalburg = {LAUFZEIT_AB} (oder neuer)")
    if "laufzeit" in werte:
        m = LAUFZEIT_RE.match(werte["laufzeit"])
        if not m or m.group(1) not in LAUFZEITEN or art not in LAUFZEITEN[m.group(1)]:
            fehler(f"{ordnername}: laufzeit = chromium oder chromium >=<version> (nur Web-Apps, keine Bindung „=“)")
        if noch_nicht or saalburg_von(werte) < LAUFZEIT_AB:
            fehler(f"{ordnername}: laufzeit = … : das System-Update dafür ist noch nicht veröffentlicht" if noch_nicht
                   else f"{ordnername}: laufzeit = … braucht saalburg = {LAUFZEIT_AB} (oder neuer)")


def modelle_pruefen(quelle, kennung, werte):
    """modelle = … und modelle.conf, mit denselben Regeln wie Saalburg beim Installieren"""
    pfad = os.path.join(quelle, "modelle.conf")
    if "modelle" not in werte:
        if os.path.exists(pfad):
            fehler(f"{kennung}: modelle.conf ohne modelle = <Adressen> in der app.conf")
        return
    wirte = [re.sub(r":443$", "", t.strip().lower()) for t in werte["modelle"].split(",")]
    if len(wirte) > 8 or any(not HOSTNAME_RE.match(t) for t in wirte):
        fehler(f"{kennung}: modelle = Namen wie huggingface.co (keine IP-Adressen, höchstens 8)")
    if werte.get("werkzeug") != "ja":
        fehler(f"{kennung}: modelle = … nur mit werkzeug = ja")
    if saalburg_von(werte) < MODELLE_AB:
        fehler(f"{kennung}: modelle = … braucht saalburg = {MODELLE_AB} (oder neuer)")
    if not os.path.isfile(pfad) or os.path.getsize(pfad) > 32 * 1024:
        fehler(f"{kennung}: modelle.conf fehlt oder ist größer als 32 KB")
        return
    eintraege, e = {}, None
    with open(pfad, encoding="utf-8") as f:
        for nr, z in enumerate(f, 1):
            z = z.strip()
            if not z or z.startswith("#"):
                continue
            m = re.fullmatch(r"\[([a-z0-9][a-z0-9._-]{0,30})\]", z)
            if m:
                if m.group(1) in eintraege:
                    fehler(f"{kennung}/modelle.conf Zeile {nr}: Name doppelt")
                e = eintraege[m.group(1)] = {}
                continue
            s, gleich, w = (t.strip() for t in z.partition("="))
            if e is None or not gleich or s not in MODELL_PFLICHT:
                fehler(f"{kennung}/modelle.conf Zeile {nr}: [name], dann {', '.join(MODELL_PFLICHT)}")
                return
            e[s] = w
    if not 1 <= len(eintraege) <= 32:
        fehler(f"{kennung}/modelle.conf: 1 bis 32 Modelle")
    dateien = [x.get("datei") for x in eintraege.values()]
    for name, x in eintraege.items():
        wo = f"{kennung}/modelle.conf [{name}]"
        if any(not x.get(s) for s in MODELL_PFLICHT):
            fehler(f"{wo}: {', '.join(MODELL_PFLICHT)} sind Pflicht")
            continue
        m = re.fullmatch(r"https://([^/?#@\s]+)/[!-~]*", x["adresse"])
        if not m or len(x["adresse"]) > 400 or re.search(r'["\\{\[]', x["adresse"]):
            fehler(f"{wo}: adresse = https://…")
        elif re.sub(r":443$", "", m.group(1).lower()) not in wirte:
            fehler(f"{wo}: {m.group(1)} steht nicht in modelle = … der app.conf")
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9._-]{0,95}", x["datei"]) or x["datei"].endswith(".sha256") or dateien.count(x["datei"]) > 1:
            fehler(f"{wo}: datei ungültig oder doppelt")
        if not re.fullmatch(r"[0-9]{1,12}", x["groesse"]) or not 0 < int(x["groesse"]) <= 100_000_000_000:
            fehler(f"{wo}: groesse in Bytes (höchstens 100 GB)")
        if not re.fullmatch(r"[0-9a-f]{64}", x["sha256"]):
            fehler(f"{wo}: sha256 = 64 Hex-Zeichen (klein)")
        if len(x["titel"].encode()) > 80 or len(x["lizenz"].encode()) > 60:
            fehler(f"{wo}: titel höchstens 80, lizenz höchstens 60 Bytes")


def laufzeit_herausgeber(quelle, kennung, werte):
    """Laufzeiten nur vom Herausgeber gebaut (Quellenliste, Lizenzen, Archiv)"""
    if werte.get("art") != "laufzeit":
        return
    for n in ("QUELLEN.txt", "LIZENZEN", "entpacken.conf"):
        if not os.path.exists(os.path.join(quelle, n)):
            fehler(f"{kennung}: Laufzeit ohne {n} – Laufzeiten kommen nur aus dem Bau des Herausgebers")


HINWEIS_MAX = 800


def hinweise_pruefen(ordner, kennung, werte):
    """claude_hinweise.txt (PLATTFORM.md Abschnitt 9): nur Web-Apps, UTF-8-Text, höchstens
    HINWEIS_MAX Bytes, keine Steuerzeichen außer Zeilenumbruch und Tab"""
    pfad = os.path.join(ordner, "claude_hinweise.txt")
    if not os.path.exists(pfad):
        return
    if os.path.islink(pfad) or not os.path.isfile(pfad):
        fehler(f"{kennung}/claude_hinweise.txt: keine gewöhnliche Datei")
    if werte.get("art") != "web":
        fehler(f"{kennung}/claude_hinweise.txt: nur für Web-Apps (art = web); eigene MCP-Server haben „instructions“")
    daten = open(pfad, "rb").read()
    if len(daten) > HINWEIS_MAX:
        fehler(f"{kennung}/claude_hinweise.txt: {len(daten)} Bytes, höchstens {HINWEIS_MAX}")
    try:
        text = daten.decode("utf-8")
    except UnicodeDecodeError:
        fehler(f"{kennung}/claude_hinweise.txt: kein UTF-8")
    if any(ord(c) < 0x20 and c not in "\n\t" or ord(c) == 0x7f for c in text):
        fehler(f"{kennung}/claude_hinweise.txt: Steuerzeichen")
    if not text.strip():
        fehler(f"{kennung}/claude_hinweise.txt: leer")


def kategorie_pruefen(kennung, werte):
    """Kategorie im Katalog: Pflicht, eine der festen; store/<kennung>/info.conf gleich oder ohne"""
    k = werte.get("kategorie", "")
    if k not in KATEGORIEN:
        fehler(f"{kennung}: kategorie {'fehlt' if not k else f'„{k}“ unbekannt'} – eine von: {', '.join(KATEGORIEN)}")
    if k == "Claude-Werkzeuge" and werte.get("werkzeug") != "ja":
        fehler(f"{kennung}: kategorie = Claude-Werkzeuge nur mit werkzeug = ja")
    info = os.path.join(WURZEL, "store", kennung, "info.conf")
    if os.path.exists(info):
        for roh in open(info, encoding="utf-8").read().splitlines():
            z = roh.strip()
            if "=" in z and not z.startswith("#"):
                s, w = (t.strip() for t in z.split("=", 1))
                if s == "kategorie" and w != k:
                    fehler(f"store/{kennung}/info.conf: kategorie „{w}“ weicht von app.conf („{k}“) ab")


def pfad_muster(werte):
    """Erlaubte Namen im Paket: mit @ nur für Werkzeug-Apps ab Saalburg AT_AB"""
    return PFAD_WERKZEUG_RE if werte.get("werkzeug") == "ja" and saalburg_von(werte) >= AT_AB else PFAD_RE


def saalburg_von(werte):
    w = werte.get("saalburg", "")
    return int(w) if re.match(r"^[0-9]{12}$", w) else 0


def werkzeuge_lesen(wert, ordnername):
    """[(kennung, bedingung, version)], bedingung „“, „=“ oder „>=“"""
    liste = []
    for teil in wert.split(","):
        m = WERKZEUG_RE.match(teil.strip())
        if not m:
            fehler(f"{ordnername}: werkzeuge = zig, wine =11.0-1, bau >=2.0 („{teil.strip()}“ ungültig)")
        k, bed, ver = m.group(1), m.group(2) or "", m.group(3) or ""
        if k == ordnername or any(k == x[0] for x in liste):
            fehler(f"{ordnername}: werkzeuge: {k} doppelt oder die App selbst")
        liste.append((k, bed, ver))
    if not 1 <= len(liste) <= 4:
        fehler(f"{ordnername}: werkzeuge: höchstens 4")
    return liste


def version_vergleich(a, b):
    """Wie Saalburg: Teile zwischen . und - numerisch, sonst als Text; -1, 0, 1"""
    ta, tb = re.split(r"[.-]", a), re.split(r"[.-]", b)
    for i in range(max(len(ta), len(tb))):
        if i >= len(ta):
            return -1
        if i >= len(tb):
            return 1
        x, y = ta[i], tb[i]
        if x.isdigit() and y.isdigit():
            x, y = int(x), int(y)
        if x != y:
            return -1 if x < y else 1
    return 0


def passt(bed, ver, version):
    if bed == "=":
        return version == ver
    if bed == ">=":
        return version_vergleich(version, ver) >= 0
    return True


def oktal(wert, laenge):
    return (b"%0*o" % (laenge - 1, wert)) + b"\0"


def kopf(pfad, ordner, ausfuehrbar, groesse):
    b = bytearray(512)
    p = pfad.encode()
    if len(p) <= 100:
        b[0:len(p)] = p
    else:
        schnitt = next((i for i in range(len(p)) if p[i:i + 1] == b"/" and i <= 155 and len(p) - i - 1 <= 100), None)
        if schnitt is None:
            fehler(f"Pfad zu lang: {pfad}")
        b[345:345 + schnitt] = p[:schnitt]
        b[0:len(p) - schnitt - 1] = p[schnitt + 1:]
    b[100:108] = oktal(0o755 if (ordner or ausfuehrbar) else 0o644, 8)
    b[108:116] = oktal(0, 8)
    b[116:124] = oktal(0, 8)
    b[124:136] = oktal(groesse, 12)
    b[136:148] = oktal(0, 12)
    b[156:157] = b"5" if ordner else b"0"
    b[257:263] = b"ustar\0"
    b[263:265] = b"00"
    b[148:156] = b" " * 8
    summe = sum(b)
    b[148:156] = (b"%06o" % summe) + b"\0 "
    return bytes(b)


def tar_schreiben(ordner, ziel, muster=PFAD_RE):
    """tar wie tar_bauen, aber in die offene Datei `ziel` (große Pakete);
    gibt (sha256-Bytes, Größe, Einträge) zurück"""
    h = hashlib.sha256()
    stand = {"groesse": 0, "eintraege": 0}

    def raus(b):
        h.update(b)
        ziel.write(b)
        stand["groesse"] += len(b)

    def gehen(rel):
        voll = os.path.join(ordner, rel) if rel else ordner
        for name in sorted(os.listdir(voll)):
            pfad = f"{rel}/{name}" if rel else name
            ganz = os.path.join(ordner, pfad)
            if not muster.match(name):
                fehler(f"Name nicht erlaubt: {pfad} ({NAMEN_TEXT})")
            if os.path.islink(ganz):
                fehler(f"Links nicht erlaubt: {pfad}")
            stand["eintraege"] += 1
            if os.path.isdir(ganz):
                raus(kopf(pfad, True, True, 0))
                gehen(pfad)
            elif os.path.isfile(ganz):
                groesse = os.path.getsize(ganz)
                raus(kopf(pfad, False, os.access(ganz, os.X_OK), groesse))
                with open(ganz, "rb") as f:
                    rest = groesse
                    while rest > 0:
                        b = f.read(min(rest, 1 << 20))
                        if not b:
                            fehler(f"{pfad} änderte sich beim Lesen")
                        raus(b)
                        rest -= len(b)
                raus(b"\0" * ((512 - groesse % 512) % 512))
            else:
                fehler(f"Nur Dateien und Ordner: {pfad}")

    gehen("")
    raus(b"\0" * 1024)
    return h.digest(), stand["groesse"], stand["eintraege"]


def tar_bauen(ordner, muster=PFAD_RE):
    teile = []

    def gehen(rel):
        voll = os.path.join(ordner, rel) if rel else ordner
        for name in sorted(os.listdir(voll)):
            pfad = f"{rel}/{name}" if rel else name
            ganz = os.path.join(ordner, pfad)
            if not muster.match(name):
                fehler(f"Name nicht erlaubt: {pfad} ({NAMEN_TEXT})")
            if os.path.islink(ganz):
                fehler(f"Links nicht erlaubt: {pfad}")
            if os.path.isdir(ganz):
                teile.append(kopf(pfad, True, True, 0))
                gehen(pfad)
            elif os.path.isfile(ganz):
                with open(ganz, "rb") as f:
                    daten = f.read()
                teile.append(kopf(pfad, False, os.access(ganz, os.X_OK), len(daten)))
                teile.append(daten + b"\0" * ((512 - len(daten) % 512) % 512))
            else:
                fehler(f"Nur Dateien und Ordner: {pfad}")

    gehen("")
    teile.append(b"\0" * 1024)
    return b"".join(teile)


# --- Archive beim Bauen entpacken (entpacken.conf) -------------------------------

def entpacken_lesen(quelle, kennung):
    """[(archiv, sha256, aus, nach, teile)] aus apps/<kennung>/entpacken.conf"""
    pfad = os.path.join(quelle, "entpacken.conf")
    if not os.path.exists(pfad):
        return []
    liste = []
    for nr, roh in enumerate(open(pfad, encoding="utf-8").read().splitlines(), 1):
        z = roh.strip()
        if not z or z.startswith("#"):
            continue
        k, _, w = (t.strip() for t in z.partition("="))
        if k != "entpacken" or not w:
            fehler(f"{kennung}/entpacken.conf Zeile {nr}: entpacken = <archiv> sha256=<hex> [aus=…] [nach=…]")
        teile = w.split()
        archiv, opt = teile[0], {}
        for t in teile[1:]:
            a, _, b = t.partition("=")
            if a not in ("sha256", "aus", "nach", "teile") or not b or a in opt:
                fehler(f"{kennung}/entpacken.conf Zeile {nr}: unbekannt oder doppelt: {t}")
            opt[a] = b
        if not re.match(r"^[0-9a-f]{64}$", opt.get("sha256", "")):
            fehler(f"{kennung}/entpacken.conf Zeile {nr}: sha256=<64 Hex-Zeichen> fehlt")
        teile_n = 0
        if "teile" in opt:
            if not re.match(r"^[1-9][0-9]?$", opt["teile"]) or archiv.startswith("https://"):
                fehler(f"{kennung}/entpacken.conf Zeile {nr}: teile=<1–99> nur für Archive im App-Ordner")
            teile_n = int(opt["teile"])
            for i in range(1, teile_n + 1):
                if not PFAD_RE.match(archiv) or not os.path.isfile(os.path.join(quelle, f"{archiv}.{i}")):
                    fehler(f"{kennung}/entpacken.conf Zeile {nr}: Teil {archiv}.{i} fehlt im App-Ordner")
        elif archiv.startswith("https://"):
            pass
        elif not PFAD_RE.match(archiv) or not os.path.isfile(os.path.join(quelle, archiv)):
            fehler(f"{kennung}/entpacken.conf Zeile {nr}: Archiv {archiv} fehlt im App-Ordner (oder https-Adresse)")
        for o in ("aus", "nach"):
            if o in opt and not all(PFAD_RE.match(t) and t not in (".", "..") for t in opt[o].split("/")):
                fehler(f"{kennung}/entpacken.conf Zeile {nr}: {o}= ungültig")
        liste.append((archiv, opt["sha256"], opt.get("aus", ""), opt.get("nach", ""), teile_n))
    return liste


# Namen im Quell-Archiv: wie im Paket, dazu „@“ und „~“ (Go-Module: go/<modul>@<version>.zip)
QT_NAME_RE = re.compile(r"^[A-Za-z0-9._+@~-]{1,200}$")
QT_ZEILE = re.compile(r"^datei\s*=\s*(\S+)\s+(https://\S+)\s+sha256=([0-9a-f]{64})(?:\s+spiegel=(https://\S+))?$")


def quelltext_lesen(quelle, kennung, werte):
    """apps/<kennung>/quelltext.conf → [(pfad im archiv, adresse, sha256, spiegel)] oder None.
    Apps mit fremder Software unter Copyleft-Lizenz (Werkzeug-Apps, oder z. B. vm-laeufer mit eigenem
    QEMU): „Katalog bauen“ lädt jede Datei, prüft sie und legt alles als
    <kennung>-<version>-quelltext.tar.xz neben das Paket in das Release <kennung>-<version>
    (Quellenliste: QUELLEN.txt im Paket); das Paket einer solchen App ist immer ein Release-Anhang. Je Zeile:
      datei = <pfad im archiv> <https-adresse> sha256=<hex> [spiegel=<https-adresse>]"""
    pfad = os.path.join(quelle, "quelltext.conf")
    if not os.path.exists(pfad):
        return None
    if saalburg_von(werte) < OSAPP2_AB:
        # Das Paket wird Release-Anhang (Adresse außerhalb des Zweigs veroeffentlicht)
        fehler(f"{kennung}/quelltext.conf: braucht saalburg = {OSAPP2_AB} (oder neuer), das Paket wird Release-Anhang")
    liste, gesehen = [], set()
    for nr, z in enumerate(open(pfad, encoding="utf-8").read().splitlines(), 1):
        z = z.strip()
        if not z or z.startswith("#"):
            continue
        m = QT_ZEILE.match(z)
        teile = m.group(1).split("/") if m else []
        if not m or not all(QT_NAME_RE.match(t) and t not in (".", "..") for t in teile):
            fehler(f"{kennung}/quelltext.conf Zeile {nr}: datei = <pfad im archiv> <https-adresse> sha256=<hex> [spiegel=<https-adresse>]")
        if m.group(1) in gesehen or m.group(1) in ("LIESMICH.txt", "QUELLEN.md"):
            fehler(f"{kennung}/quelltext.conf Zeile {nr}: {m.group(1)} doppelt oder reserviert")
        gesehen.add(m.group(1))
        liste.append(m.groups())
    if not liste:
        fehler(f"{kennung}/quelltext.conf: keine Zeile „datei = …“")
    return liste


def quelltext_bauen(quelle, kennung, version, liste, ziel, cache):
    """Quell-Archiv <ziel> (.tar.xz): jede Datei geladen und geprüft, dazu QUELLEN.md
    (QUELLEN.txt der App) und LIESMICH.txt; tar sortiert, Zeit 0, root"""
    import lzma
    texte = [f"Quelltext zur Werkzeug-App {kennung} {version} im Saalburg-Katalog: Bauanleitungen (APKBUILD),",
             "Patches und Original-Archive der Pakete unter Copyleft-Lizenz; Quellenliste: QUELLEN.md.",
             "Anfragen zum Quelltext: Issues von timelesstalesclassics/saalburg-katalog.", ""]

    def eintrag(t, name, pfad=None, roh=None):
        info = tarfile.TarInfo(name)
        info.mtime, info.uid, info.gid, info.uname, info.gname, info.mode = 0, 0, 0, "root", "root", 0o644
        if roh is not None:
            info.size = len(roh)
            t.addfile(info, io.BytesIO(roh))
        else:
            info.size = os.path.getsize(pfad)
            with open(pfad, "rb") as f:
                t.addfile(info, f)
    with lzma.open(ziel, "wb", preset=6) as x, tarfile.open(fileobj=x, mode="w", format=tarfile.GNU_FORMAT) as t:
        if os.path.exists(os.path.join(quelle, "QUELLEN.txt")):
            eintrag(t, "QUELLEN.md", os.path.join(quelle, "QUELLEN.txt"))
        for name, adresse, sha, spiegel in sorted(liste):
            try:
                pfad = archiv_holen(quelle, adresse, sha, cache)
            except (OSError, SystemExit) as e:
                if not spiegel:
                    raise
                print(f"  {name}: {adresse} nicht nutzbar ({e}), Spiegel", flush=True)
                pfad = archiv_holen(quelle, spiegel, sha, cache)
            eintrag(t, name, pfad)
            texte.append(f"{name}  sha256 {sha}  {adresse}")
        eintrag(t, "LIESMICH.txt", roh=("\n".join(texte) + "\n").encode())


def datei_sha256(pfad):
    h = hashlib.sha256()
    with open(pfad, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def archiv_holen(quelle, archiv, sha, cache, teile=0):
    """Pfad des geprüften Archivs (https: einmal in den Cache laden; teile: <archiv>.1 … .N
    aus dem App-Ordner im Cache zusammensetzen)"""
    if teile:
        os.makedirs(cache, exist_ok=True)
        pfad = os.path.join(cache, sha)
        if not (os.path.exists(pfad) and datei_sha256(pfad) == sha):
            with open(pfad + ".neu", "wb") as f:
                for i in range(1, teile + 1):
                    with open(os.path.join(quelle, f"{archiv}.{i}"), "rb") as q:
                        shutil.copyfileobj(q, f, 1 << 20)
            os.replace(pfad + ".neu", pfad)
    elif archiv.startswith("https://"):
        os.makedirs(cache, exist_ok=True)
        pfad = os.path.join(cache, sha)
        if not (os.path.exists(pfad) and datei_sha256(pfad) == sha):
            print(f"  lade {archiv}", flush=True)
            with urllib.request.urlopen(archiv, timeout=300) as r, open(pfad + ".neu", "wb") as f:
                shutil.copyfileobj(r, f, 1 << 20)
            os.replace(pfad + ".neu", pfad)
    else:
        pfad = os.path.join(quelle, archiv)
    ist = datei_sha256(pfad)
    if ist != sha:
        fehler(f"{archiv}: SHA-256 {ist} statt {sha}")
    return pfad


def archiv_entpacken(pfad, aus, ziel, muster=PFAD_RE):
    """Nur Dateien und Ordner unter `aus/` nach `ziel` (Rechte: nur das Ausführen-Bit zählt)"""
    praefix = aus.rstrip("/") + "/" if aus else ""
    n = 0
    with tarfile.open(pfad, "r:*") as t:
        for m in t:
            name = m.name[2:] if m.name.startswith("./") else m.name
            if praefix:
                if name.rstrip("/") == praefix.rstrip("/"):
                    continue
                if not name.startswith(praefix):
                    fehler(f"{os.path.basename(pfad)}: Eintrag außerhalb von aus={aus}: {m.name}")
                name = name[len(praefix):]
            name = name.rstrip("/")
            if not name:
                continue
            if not all(muster.match(t) and t not in (".", "..") for t in name.split("/")):
                fehler(f"{os.path.basename(pfad)}: Name nicht erlaubt: {m.name} ({NAMEN_TEXT})")
            if not (m.isfile() or m.isdir()):
                fehler(f"{os.path.basename(pfad)}: nur Dateien und Ordner erlaubt (Link o. Ä.): {m.name}")
            voll = os.path.join(ziel, name)
            if m.isdir():
                os.makedirs(voll, exist_ok=True)
            else:
                os.makedirs(os.path.dirname(voll), exist_ok=True)
                if os.path.exists(voll):
                    fehler(f"{os.path.basename(pfad)}: doppelt: {name}")
                with t.extractfile(m) as q, open(voll, "wb") as f:
                    shutil.copyfileobj(q, f, 1 << 20)
                os.chmod(voll, 0o755 if m.mode & 0o111 else 0o644)
            n += 1
    return n


def bauordner(quelle, kennung, arbeit, cache, muster=PFAD_RE):
    """Ordner, aus dem das Paket entsteht: der App-Ordner selbst oder (mit
    entpacken.conf) eine Kopie ohne die Archive, mit deren Inhalt"""
    liste = entpacken_lesen(quelle, kennung)
    if not liste:
        return quelle
    ziel = os.path.join(arbeit, kennung)
    lokale = set()
    for a, _, _, _, teile in liste:
        if teile:
            lokale |= {f"{a}.{i}" for i in range(1, teile + 1)}
        elif not a.startswith("https://"):
            lokale.add(a)

    def ohne_archive(ordner, namen):
        return [n for n in namen if ordner == quelle and n in lokale]
    shutil.copytree(quelle, ziel, ignore=ohne_archive, symlinks=True)
    for archiv, sha, aus, nach, teile in liste:
        pfad = archiv_holen(quelle, archiv, sha, cache, teile)
        unter = os.path.join(ziel, nach) if nach else ziel
        os.makedirs(unter, exist_ok=True)
        print(f"  {kennung}: {archiv} → {nach or '.'} ({archiv_entpacken(pfad, aus, unter, muster)} Einträge)", flush=True)
    return ziel


def zstd_komprimieren(ein, aus):
    """tar-Datei → zstd (Stufe 19, Fenster 8 MiB: so viel hält Saalburgs Entpacker vor)"""
    try:
        import zstandard
    except ImportError:
        fehler("Python-Modul zstandard fehlt (pip install zstandard)")
    p = zstandard.ZstdCompressionParameters.from_level(ZSTD_STUFE, window_log=23, write_checksum=0, threads=-1)
    c = zstandard.ZstdCompressor(compression_params=p)
    with open(ein, "rb") as q, open(aus, "wb") as z:
        c.copy_stream(q, z, read_size=1 << 20, write_size=1 << 20)


def paket_bauen(ordner, kennung, werte, name, geheim, arbeit, bekannt=None):
    """Paket (Datei unter arbeit) bauen; gibt (pfad, osapp2, inhalt-sha256-hex, einträge) zurück.
    `bekannt`: Inhalt eines schon veröffentlichten Release-Anhangs dieser Version – ist das tar
    gleich, wird nicht neu komprimiert (pfad None)"""
    tar_pfad = os.path.join(arbeit, f"{kennung}.tar")
    with open(tar_pfad, "wb") as f:
        inhalt, groesse, eintraege = tar_schreiben(ordner, f, pfad_muster(werte))
    if bekannt is not None and bekannt == inhalt.hex():
        os.remove(tar_pfad)
        return None, None, inhalt.hex(), eintraege
    ziel = os.path.join(arbeit, f"{kennung}-{werte['version']}.osapp")
    gross = groesse > TAR_GRENZE or eintraege > EINTRAEGE_ALT
    if not gross:
        with open(tar_pfad, "rb") as f:
            tar = f.read()
        with open(ziel, "wb") as f:
            f.write(signiert(b"OSAPP1-SIGNATUR\0", b"OSAPP1\n", name, tar, geheim))
        os.remove(tar_pfad)
        return ziel, False, inhalt.hex(), eintraege
    if eintraege > EINTRAEGE_MAX or groesse > ENTPACKT_MAX:
        fehler(f"{kennung}: {eintraege} Einträge / {groesse >> 20} MB – höchstens {EINTRAEGE_MAX} bzw. 4 GB")
    if saalburg_von(werte) < OSAPP2_AB:
        fehler(f"{kennung}: großes Paket ({groesse >> 20} MB, {eintraege} Einträge) wird komprimiert (OSAPP2) "
               f"und braucht saalburg = {OSAPP2_AB} (oder neuer) in app.conf")
    zst = tar_pfad + ".zst"
    zstd_komprimieren(tar_pfad, zst)
    os.remove(tar_pfad)
    komp = bytes.fromhex(datei_sha256(zst))
    digest = hashlib.sha256(komp + inhalt + struct.pack("<Q", groesse)).digest()
    sig = geheim.sign(b"OSAPP2-SIGNATUR\0" + digest)
    kopf_text = (f"OSAPP2\nschluessel: {name}\nsignatur: {sig.hex()}\ninhalt: {inhalt.hex()}\n"
                 f"groesse: {groesse}\n\n").encode()
    with open(ziel, "wb") as f, open(zst, "rb") as q:
        f.write(kopf_text)
        shutil.copyfileobj(q, f, 1 << 20)
    os.remove(zst)
    return ziel, True, inhalt.hex(), eintraege


# --- Release-Anhänge --------------------------------------------------------------

def anhaenge_lesen(pfad):
    """{(kennung, version): (bytes, sha256, url, inhalt)} aus anhaenge.txt"""
    liste = {}
    if pfad and os.path.exists(pfad):
        for z in open(pfad, encoding="utf-8").read().splitlines():
            if not z.strip() or z.startswith("#"):
                continue
            k, v, b, sha, url, inhalt = z.split("|")
            liste[(k, v)] = (int(b), sha, url, inhalt)
    return liste


def store_zusatz(kennung, aus):
    """Zeilen aus store/<kennung>/ (Kategorie, Text, Bilder); Bilder nach aus/bilder/<kennung>/"""
    ordner = os.path.join(WURZEL, "store", kennung)
    if not os.path.isdir(ordner):
        return []
    zeilen = []
    info = os.path.join(ordner, "info.conf")
    if os.path.exists(info):
        for nr, roh in enumerate(open(info, encoding="utf-8").read().splitlines(), 1):
            z = roh.strip()
            if not z or z.startswith("#"):
                continue
            if "=" not in z:
                fehler(f"store/{kennung}/info.conf Zeile {nr}: ohne „=“")
            k, w = (t.strip() for t in z.split("=", 1))
            if k == "kategorie":
                if w not in KATEGORIEN:
                    fehler(f"store/{kennung}: kategorie „{w}“ unbekannt – eine von: {', '.join(KATEGORIEN)}")
                zeilen.append(f"kategorie = {kennung}|{w}")
            elif k == "empfohlen":
                if w not in ("ja", "nein"):
                    fehler(f"store/{kennung}: empfohlen = ja oder nein")
                zeilen.append(f"empfohlen = {kennung}|{w}")
            else:
                fehler(f"store/{kennung}/info.conf: unbekannte Angabe {k}")
    text = os.path.join(ordner, "text.txt")
    if os.path.exists(text):
        t = open(text, encoding="utf-8").read().strip()
        if len(t) > 1200 or "|" in t:
            fehler(f"store/{kennung}/text.txt: höchstens 1200 Zeichen, ohne |")
        zeilen.append(f"text = {kennung}|" + t.replace("\r", "").replace("\n", "\\n"))
    bilder = sorted(n for n in os.listdir(ordner) if n.lower().endswith(".png"))
    if len(bilder) > 4:
        fehler(f"store/{kennung}: höchstens 4 Bilder")
    eintraege = []
    for name in bilder:
        if not PFAD_RE.match(name):
            fehler(f"store/{kennung}/{name}: Name nicht erlaubt")
        daten = open(os.path.join(ordner, name), "rb").read()
        if len(daten) > 2 * 1024 * 1024 or not daten.startswith(b"\x89PNG"):
            fehler(f"store/{kennung}/{name}: kein PNG oder größer als 2 MB")
        ziel = os.path.join(aus, "bilder", kennung)
        os.makedirs(ziel, exist_ok=True)
        shutil.copyfile(os.path.join(ordner, name), os.path.join(ziel, name))
        eintraege.append(f"bilder/{kennung}/{name}:" + hashlib.sha256(daten).hexdigest())
    if eintraege:
        zeilen.append(f"bilder = {kennung}|" + ",".join(eintraege))
    return zeilen


def schluessel_laden():
    zeile = os.environ.get("OSAPP_SCHLUESSEL", "").strip()
    teile = zeile.split()
    if len(teile) != 3 or teile[0] != "ed25519-geheim" or len(teile[1]) != 64:
        fehler("OSAPP_SCHLUESSEL fehlt oder ist kein geheimer Schlüssel (ed25519-geheim <hex> <name>)")
    return Ed25519PrivateKey.from_private_bytes(bytes.fromhex(teile[1])), teile[2]


def signiert(vorsatz, magie, name, inhalt, geheim):
    sig = geheim.sign(vorsatz + hashlib.sha256(inhalt).digest())
    return magie + f"schluessel: {name}\nsignatur: {sig.hex()}\n\n".encode() + inhalt


def werkzeuge_pruefen(alle):
    """werkzeuge-Angaben gegen den Katalog: Werkzeug muss es geben, mit werkzeug = ja"""
    for kennung, werte in alle.items():
        if "werkzeuge" not in werte:
            continue
        for k, bed, ver in werkzeuge_lesen(werte["werkzeuge"], kennung):
            if k not in alle or alle[k].get("werkzeug") != "ja":
                fehler(f"{kennung}: werkzeuge nennt {k}, das ist keine Werkzeug-App im Katalog (werkzeug = ja)")


def main():
    if len(sys.argv) == 2 and sys.argv[1] == "--pruefen":
        # Nur prüfen (ohne Schlüssel), z. B. vor einem Pull Request: app.conf aller Apps
        # (bricht mit FEHLER ab), Kategorie, entpacken.conf, werkzeuge und aussehen.css
        apps = os.path.join(WURZEL, "apps")
        alle = {}
        for kennung in sorted(os.listdir(apps)):
            conf = os.path.join(apps, kennung, "app.conf")
            if os.path.isfile(conf):
                alle[kennung] = conf_lesen(open(conf, encoding="utf-8").read(), kennung)
                kategorie_pruefen(kennung, alle[kennung])
                hinweise_pruefen(os.path.join(apps, kennung), kennung, alle[kennung])
                laufzeit_herausgeber(os.path.join(apps, kennung), kennung, alle[kennung])
                modelle_pruefen(os.path.join(apps, kennung), kennung, alle[kennung])
                entpacken_lesen(os.path.join(apps, kennung), kennung)
                quelltext_lesen(os.path.join(apps, kennung), kennung, alle[kennung])
        werkzeuge_pruefen(alle)
        sys.exit(0 if aussehen_aller(apps) else 1)
    if len(sys.argv) == 4 and sys.argv[1] == "--quelltext":
        # Nur das Quell-Archiv einer App bauen (Tests): lädt und prüft jede Datei aus quelltext.conf
        quelle = os.path.abspath(sys.argv[2])
        kennung = os.path.basename(quelle.rstrip("/"))
        werte = conf_lesen(open(os.path.join(quelle, "app.conf"), encoding="utf-8").read(), kennung)
        qt = quelltext_lesen(quelle, kennung, werte) or fehler(f"{kennung}: keine quelltext.conf")
        quelltext_bauen(quelle, kennung, werte["version"], qt, sys.argv[3], os.path.join(tempfile.gettempdir(), "katalog-cache"))
        print(f"{sys.argv[3]}: {len(qt)} Dateien, {os.path.getsize(sys.argv[3])} Bytes")
        return
    if len(sys.argv) == 4 and sys.argv[1] == "--paket":
        # Ein Paket bauen (Tests): Schlüssel aus OSAPP_SCHLUESSEL, ohne Abgleich mit schluessel/
        quelle = os.path.abspath(sys.argv[2])
        kennung = os.path.basename(quelle.rstrip("/"))
        werte = conf_lesen(open(os.path.join(quelle, "app.conf"), encoding="utf-8").read(), kennung)
        geheim, name = schluessel_laden()
        with tempfile.TemporaryDirectory() as arbeit:
            ordner = bauordner(quelle, kennung, arbeit, os.path.join(tempfile.gettempdir(), "katalog-cache"), pfad_muster(werte))
            pfad, zwei, inhalt, eintraege = paket_bauen(ordner, kennung, werte, name, geheim, arbeit)
            shutil.move(pfad, sys.argv[3])
        print(f"{sys.argv[3]}: {'OSAPP2' if zwei else 'OSAPP1'}, {eintraege} Einträge, {os.path.getsize(sys.argv[3])} Bytes")
        return
    args = sys.argv[1:]
    bisher = None
    if "--bisher" in args:
        i = args.index("--bisher")
        bisher = args[i + 1]
        del args[i:i + 2]
    if len(args) != 1:
        fehler("Aufruf: katalog_bauen.py <ausgabe-ordner> [--bisher <anhaenge.txt>] | --paket <ordner> <ziel> | --pruefen")
    if not aussehen_aller(os.path.join(WURZEL, "apps")):
        fehler("aussehen.css verstößt gegen die Regeln (siehe oben)")
    aus = args[0]
    os.makedirs(os.path.join(aus, "pakete"), exist_ok=True)
    geheim, name = schluessel_laden()
    oeffentlich = geheim.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw).hex()
    erwartet = open(os.path.join(WURZEL, "schluessel", f"{name}.pub")).read().split()
    if erwartet[1] != oeffentlich:
        fehler("Geheimer Schlüssel passt nicht zu schluessel/*.pub")
    repo = os.environ.get("GITHUB_REPOSITORY", "timelesstalesclassics/saalburg-katalog")
    anhaenge = anhaenge_lesen(bisher)
    hochladen = []
    arbeit = tempfile.mkdtemp(prefix="katalog-")
    cache = os.environ.get("KATALOG_CACHE", os.path.join(tempfile.gettempdir(), "katalog-cache"))

    zeilen = []
    zusatz = []
    apps = os.path.join(WURZEL, "apps")
    alle = {}
    for kennung in sorted(os.listdir(apps)):
        if os.path.isdir(os.path.join(apps, kennung)):
            alle[kennung] = conf_lesen(open(os.path.join(apps, kennung, "app.conf"), encoding="utf-8").read(), kennung)
            kategorie_pruefen(kennung, alle[kennung])
            hinweise_pruefen(os.path.join(apps, kennung), kennung, alle[kennung])
            laufzeit_herausgeber(os.path.join(apps, kennung), kennung, alle[kennung])
            modelle_pruefen(os.path.join(apps, kennung), kennung, alle[kennung])
    werkzeuge_pruefen(alle)
    for kennung, werte in alle.items():
        quelle = os.path.join(apps, kennung)
        ordner = bauordner(quelle, kennung, arbeit, cache, pfad_muster(werte))
        alt = anhaenge.get((kennung, werte["version"]))
        pfad, zwei, inhalt, eintraege = paket_bauen(ordner, kennung, werte, name, geheim, arbeit, alt[3] if alt else None)
        if ordner != quelle:
            shutil.rmtree(ordner)
        groesse = os.path.getsize(pfad) if pfad else 0
        datei = f"{kennung}-{werte['version']}.osapp"
        # Release-Anhang: groß, Werkzeug-App, Laufzeit oder mit Quell-Archiv (quelltext.conf, liegt im selben Release)
        if (alt or groesse > GIT_GRENZE or werte.get("werkzeug") == "ja" or werte.get("art") == "laufzeit"
                or os.path.exists(os.path.join(quelle, "quelltext.conf"))):
            # Release-Anhang: je Version einmal und unveränderlich
            if groesse > ANHANG_MAX:
                fehler(f"{kennung}: Paket größer als 2 GB")
            if alt:
                if alt[3] != inhalt:
                    fehler(f"{kennung} {werte['version']} ist schon veröffentlicht, mit anderem Inhalt – version erhöhen")
                bytes_, sha, adresse, _ = alt
                print(f"  {datei}  Release-Anhang (unverändert)")
            else:
                tag = f"{kennung}-{werte['version']}"
                os.makedirs(os.path.join(aus, "..", "anhang"), exist_ok=True)
                ziel = os.path.join(os.path.dirname(os.path.abspath(aus)), "anhang", datei)
                shutil.move(pfad, ziel)
                bytes_, sha = groesse, datei_sha256(ziel)
                adresse = f"https://github.com/{repo}/releases/download/{tag}/{datei}"
                anhaenge[(kennung, werte["version"])] = (bytes_, sha, adresse, inhalt)
                hochladen.append(f"{tag}|{ziel}")
                qt = quelltext_lesen(quelle, kennung, werte)
                if qt:
                    # Quell-Archiv (Copyleft) in dasselbe Release, unveränderlich wie das Paket
                    q_ziel = os.path.join(os.path.dirname(ziel), f"{kennung}-{werte['version']}-quelltext.tar.xz")
                    quelltext_bauen(quelle, kennung, werte["version"], qt, q_ziel, cache)
                    if os.path.getsize(q_ziel) > ANHANG_MAX:
                        fehler(f"{kennung}: Quell-Archiv größer als 2 GB")
                    hochladen.append(f"{tag}|{q_ziel}")
                    print(f"  {os.path.basename(q_ziel)}  {os.path.getsize(q_ziel)} Bytes → Release-Anhang {tag} (Quelltext, {len(qt)} Dateien)")
                print(f"  {datei}  {bytes_} Bytes → Release-Anhang {tag} ({'OSAPP2' if zwei else 'OSAPP1'}, {eintraege} Einträge)")
        else:
            ziel = os.path.join(aus, "pakete", datei)
            shutil.move(pfad, ziel)
            bytes_, sha, adresse = groesse, datei_sha256(ziel), f"pakete/{datei}"
            print(f"  pakete/{datei}  {bytes_} Bytes{' (OSAPP2)' if zwei else ''}")
        zeilen.append("app = " + "|".join([kennung, werte["version"], werte.get("name", kennung),
                                            str(bytes_), sha, adresse, werte.get("beschreibung", "")]))
        conf_roh = open(os.path.join(quelle, "app.conf"), "rb").read()
        zusatz.append(f"conf = {kennung}|" + base64.b64encode(conf_roh).decode())
        zusatz.extend(store_zusatz(kennung, aus))
    # Gebundene ältere Werkzeug-Versionen bleiben installierbar (weitere app-Zeile)
    gebunden = set()
    for kennung, werte in alle.items():
        for k, bed, ver in (werkzeuge_lesen(werte["werkzeuge"], kennung) if "werkzeuge" in werte else []):
            if bed == "=" and ver != alle[k]["version"]:
                if (k, ver) not in anhaenge:
                    fehler(f"{kennung} bindet {k} ={ver}; diese Version ist nicht als Release-Anhang veröffentlicht")
                gebunden.add((k, ver))
    for k, ver in sorted(gebunden):
        bytes_, sha, adresse, _ = anhaenge[(k, ver)]
        zeilen.append("app = " + "|".join([k, ver, alle[k].get("name", k), str(bytes_), sha, adresse,
                                            alle[k].get("beschreibung", "")]))
        print(f"  {k} {ver}: gebundene Version bleibt im Katalog")
    shutil.rmtree(arbeit, ignore_errors=True)

    with open(os.path.join(aus, "anhaenge.txt"), "w", encoding="utf-8") as f:
        f.write("# kennung|version|bytes|sha256|adresse|inhalt-sha256 (Release-Anhänge, unveränderlich)\n")
        for (k, v), (b, sha, url, inhalt) in sorted(anhaenge.items()):
            f.write(f"{k}|{v}|{b}|{sha}|{url}|{inhalt}\n")
    with open(os.path.join(os.path.dirname(os.path.abspath(aus)), "hochladen.txt"), "w", encoding="utf-8") as f:
        f.write("".join(z + "\n" for z in hochladen))

    inhalt = (f"katalog = Saalburg-Apps\nstand = {int(time.time()):012d}\n" + "\n".join(zeilen + zusatz) + "\n").encode()
    with open(os.path.join(aus, "katalog.osk"), "wb") as f:
        f.write(signiert(b"OSKAT1-SIGNATUR\0", b"OSKAT1\n", name, inhalt, geheim))
    print(f"katalog.osk: {len(alle)} Apps, signiert von „{name}“; neue Release-Anhänge: {len(hochladen)}")


if __name__ == "__main__":
    main()
