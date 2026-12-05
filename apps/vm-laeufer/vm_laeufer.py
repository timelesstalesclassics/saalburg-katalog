#!/usr/bin/env python3
"""VM-Läufer: Saalburg-Tests in virtuellen Maschinen (QEMU mit KVM) auf diesem Rechner.

Läuft nur, solange der Nutzer ihn in den Einstellungen (Apps & Rechte) freigibt; Saalburg
startet und beendet ihn selbst (app.conf „laeufer = ja“, ohne Fenster). Er holt Aufträge
aus GitHub, testet nur fertig gebaute Abbilder (SHA-256 geprüft), baut selbst nichts und
schreibt die Ergebnisse zurück.

Ablauf eines Auftrags (Issue mit Label „vm-laeufer“ im Auftrags-Repo, Codeblock
„vm-laeufer“, nur vom Konto des Token-Besitzers):
  1. Kommentar „angenommen“.
  2. Quelltext des Commits als Archiv holen (Lese-Token), Abbild eines Werkstatt-Laufs holen und
     prüfen: abbild.sha256 muss die Prüfsumme aus dem Auftrag haben, jede Datei darin ihre. Ab 1.12
     liegt das Abbild als Release im Code-Repo (abbild_release = abbild-<lauf>, Anhang abbild.tar mit
     abbild_tar_sha256; Lese-Token, Umleitung ohne Token) – Releases belasten den Actions-Speicher
     nicht. Ältere Aufträge nennen ein Artefakt (abbild_artefakt).
  3. werkzeug/laeufer/lauf.py --raum sandbox aus dem Commit ausführen – eingesperrt
     (einsperren.py, Landlock): die Tests kommen weder an die Tokens noch an diesen Prozess.
  4. Protokolle und Bildschirmfotos in den Zweig „vm-laeufer-ergebnisse“ des Auftrags-Repos,
     Kommentar „fertig“ mit der Zusammenfassung, Issue schließen.

Zustand von Saalburg: /run/laeufer/<kennung>/zustand (Freigabe, Pause, Ressourcen, Recht kvm).
Rückmeldung an Saalburg: $XDG_RUNTIME_DIR/laeufer.status (zeigt die Einstellungsseite).
Pause (jemand arbeitet am Rechner, „Drosseln“/„Anhalten“): keine neuen Aufträge; lauf.py
startet keine neuen Tests. Bei „Weiterarbeiten“ (prioritaet=niedrig) geht es nachrangig weiter.

Fräsen-Sperre (ab 1.10, „sperre=ja“ im Zustand: eine App meldet „nicht unterbrechen“, z. B.
PlanetCNC während eines Programmlaufs): Die Fräse hat Vorrang. Der Läufer nimmt keine neuen
Aufträge an, ein angenommener Auftrag startet erst nach der Sperre, und laufende Tests hält er an:
SIGSTOP an den ganzen Lauf (lauf.py, Test-Skripte, QEMU – auch Nachkommen in eigenen
Prozessgruppen). Statuszeile „Fräse läuft – pausiert“. Endet die Sperre, setzt er selbst fort
(SIGCONT) und schreibt vorher Zahl und Dauer der Pausen nach $SAALBURG_LAEUFER_PAUSEN
(„anzahl=…“, „sekunden=…“, im Auftragsordner): lauf.py verlängert damit das Zeitlimit des
laufenden Tests und wiederholt einen Test einmal, der nach einer Pause fehlschlug (Zeitgrenzen
in den Tests liefen während der Pause weiter). Bau-Aufträge bricht die Sperre ab (siehe unten).

Mehrere Rechner: Saalburg nennt im Zustand den Rechnernamen (rechner=<name>, leer = beliebig).
Ein Auftrag mit „rechner = <name>“ gehört nur dem Läufer dieses Rechners; Aufträge ohne
Ziel nimmt genau ein freier Läufer. Zuteilung: Der Kommentar „angenommen“ ist der
Anspruch (mit Kennung des Läufers); danach liest der Läufer die Kommentare erneut und
arbeitet nur, wenn sein Anspruch der älteste ist (kleinste Kommentar-ID). Sonst löscht er
seinen Kommentar und lässt den Auftrag liegen.

Ohne nutzbares KVM nimmt der Läufer keinen Test an (Rückmeldung rc=kvm mit dem Grund, z. B.
„VT-x im BIOS einschalten“) – Tests in TCG wären auf dem Rechner viel zu langsam.

Auftragsart „bauen“ (art = bauen, ab 1.3): Saalburg in einer Bau-VM bauen statt testen.
  1. Quelltext des Commits (Archiv, Commit geprüft) und Bau-Abbild (Alpine mit Zig und
     Bauwerkzeugen, Kernel der VM; bauabbild.sha256 muss die Prüfsumme aus dem Auftrag haben, jede
     Datei darin ihre) holen. Ab 1.11 liegt das Bau-Abbild als Release im Code-Repo
     (bauabbild_release = bauabbild-<lauf>, Anhang bauabbild.tar mit bauabbild_tar_sha256; Lese-Token,
     Umleitung ohne Token) – Releases belasten den Actions-Speicher nicht. Ältere Aufträge nennen ein
     Artefakt (bauabbild_artefakt).
  2. werkzeug/bauvm/bauvm.py aus dem Commit eingesperrt ausführen: QEMU mit KVM, der Quelltext
     geht nur lesbar hinein (das Archiv als Laufwerk), das Ergebnis über ein Ausgabe-Laufwerk
     zurück. Der Zwischenspeicher der VM bleibt in $HOME/bau-cache (nächster Bau schneller,
     „neu = ja“ legt ihn frisch an). Netz wie bei den Tests: nur Internet, nie LAN.
  3. Manifest des Abbilds prüfen, abbild.tar und abbild.sha256 als Anhang eines Releases im
     Auftrags-Repo (Tag vm-bau-<issue>-<kennung>), Protokolle in den Ergebnis-Zweig, Kommentar
     „fertig“ mit release=, manifest= (SHA-256 von abbild.sha256) und tar_sha256=.
  Fräsen-Sperre („sperre=ja“ im Zustand) bricht den Bau ab: rc=fraese – die Fräse hat Vorrang.

Auftragsart „app-bauen“ (art = app-bauen, ab 1.6): eine App aus ihrem eigenen Repo in der Bau-VM
bauen. Ohne weiteres Token: Den Quelltext legt der Auftraggeber als Anhang quelle.tar.gz eines
Releases im Auftrags-Repo ab (quelle_release, Prüfsumme quelle_sha256 im Auftrag); der Läufer lädt
ihn mit dem Auftrags-Token und prüft Prüfsumme und Commit (app_commit, pax-Kopf des Archivs).
  1. Werkzeuge der Bau-VM aus dem Saalburg-Commit (wie beim Bau), Bau-Abbild mit Sysroot-Zusatz
     (sysroot.sqfs: Bibliotheken in den Versionen des veröffentlichten Saalburg).
  2. bauvm.py --ziel app eingesperrt: in der VM ZIG und SYSROOT gesetzt, ./bauen.sh der App;
     Ergebnis = Inhalt von katalog/apps/<app>/ (nur Dateien und Ordner, erlaubte Namen).
     Zwischenspeicher je App getrennt ($HOME/app-cache/<app>).
  3. Ergebnis gegen app.sha256 prüfen, als app.tar mit app.sha256 an ein Release im Auftrags-Repo
     (Tag vm-app-<issue>-<app>), Kommentar „fertig“ mit release=, manifest= (SHA-256 von app.sha256),
     tar_sha256=, app= und version=.

Eigenes QEMU (ab 1.9 im Paket): Saalburg stellt Apps kein QEMU bereit (weder im System noch als
Werkzeug-App). Der Läufer bringt in qemu/ ein schlankes, aus dem Quelltext gebautes QEMU mit (nur
x86_64 mit KVM und TCG, Maschine q35, nur die Geräte der Saalburg-Tests und der Bau-VM, ohne
Oberflächen, Audio-Treiber und Module; Bauanleitung, Quellen und Lizenzen in qemu/). lauf.py, die
Tests und bauvm.py finden es über PATH, SAALBURG_QEMU und SAALBURG_OVMF_CODE/_VARS. Fehlt es (Paket
beschädigt), sagt es die Statuszeile; Aufträge für diesen Rechner (rechner = <name>) lehnt der
Läufer mit rc=qemu ab, Aufträge ohne Ziel lässt er für andere Läufer liegen. (1.7–1.8 nutzten die
Werkzeug-App „qemu“, die es nicht mehr gibt.)

Aufträge auch ohne Issue-Liste (ab 1.4): GitHubs Liste der Issues kann bei Störungen
hinterherhinken, während einzelne Issues abrufbar sind. Der Läufer fragt deshalb in jeder
Runde zusätzlich die Nummern oberhalb der höchsten bekannten einzeln ab (GET /issues/<n>,
höchstens SUCHE_MAX, Ende nach zwei fehlenden Nummern in Folge) und merkt sich gefundene
offene Aufträge in $HOME/suche.json, bis sie zu sind. Label, Zustand, Autor, Ziel und Anspruch
prüft er wie bei Issues aus der Liste. Antwortet die Liste mit einem Fehler, sucht er nur einzeln.
Bei knappem Kontingent (X-RateLimit-Remaining unter KONTINGENT_RESERVE) fragt er nicht einzeln.
"""
import base64
import fcntl
import hashlib
import io
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.error
import urllib.request
import zipfile

HIER = os.path.dirname(os.path.abspath(__file__))
KENNUNG = os.environ.get("USER") or "vm-laeufer"
HOME = os.environ.get("HOME") or os.getcwd()
ZUSTAND = os.environ.get("VM_LAEUFER_ZUSTAND") or f"/run/laeufer/{KENNUNG}/zustand"
TOKENS = os.environ.get("VM_LAEUFER_TOKENS") or f"/daten/system/laeufer/{KENNUNG}"
STATUS = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or HOME, "laeufer.status")
API = os.environ.get("VM_LAEUFER_API") or "https://api.github.com"
UPLOADS = os.environ.get("VM_LAEUFER_UPLOADS") or "https://uploads.github.com"
CODE_REPO = os.environ.get("VM_LAEUFER_CODE_REPO") or "timelesstalesclassics/saalburg"
AUFTRAG_REPO = os.environ.get("VM_LAEUFER_AUFTRAG_REPO") or "timelesstalesclassics/saalburg-test"
KATALOG_ARCHIV = "https://codeload.github.com/timelesstalesclassics/saalburg-katalog/tar.gz/main"
LABEL = "vm-laeufer"
ERGEBNIS_ZWEIG = "vm-laeufer-ergebnisse"
ARBEIT = os.path.join(HOME, "arbeit")
ABBILDER = os.path.join(HOME, "abbilder")
BAU_CACHE = os.path.join(HOME, "bau-cache")
APP_CACHE = os.path.join(HOME, "app-cache")
QUELLE_MAX = 1 << 30
TAGEBUCH = os.path.join(HOME, "auftraege.json")
SUCHE = os.path.join(HOME, "suche.json")
SUCHE_MAX = 6
KONTINGENT_RESERVE = 300
ABFRAGE_S = 30
ERGEBNIS_MAX = 40 * 1024 * 1024
DATEI_MAX = 8 * 1024 * 1024

# Anspruch: <!-- vm-laeufer:angenommen laeufer=<id> rechner=<name|-> --> (ältere Stände: ohne Angaben)
MARKE_AN = "<!-- vm-laeufer:angenommen"
ANSPRUCH_RE = re.compile(r"<!-- vm-laeufer:angenommen(?: laeufer=([0-9a-f]{8,32}))?(?: rechner=([A-Za-z0-9_-]{1,32}))? -->")
ANSPRUCH_WARTEN = float(os.environ.get("VM_LAEUFER_ANSPRUCH_S") or "3")
LAEUFER_ID = os.path.join(HOME, "laeufer-id")
MARKE_FERTIG = "<!-- vm-laeufer:fertig"

NAME_RE = re.compile(r"^[A-Za-z0-9_.\-/]{1,200}$")
HEX40 = re.compile(r"^[0-9a-f]{40}$")
HEX64 = re.compile(r"^[0-9a-f]{64}$")
TESTS_RE = re.compile(r"^[A-Za-z0-9_.,:=/+\-; ]*$")


def sag(text):
    print(time.strftime("%H:%M:%S ") + text, flush=True)


# ---------------------------------------------------------------------------
# Zustand von Saalburg, Rückmeldung
# ---------------------------------------------------------------------------

def zustand():
    try:
        with open(ZUSTAND) as f:
            return dict(z.split("=", 1) for z in f.read().splitlines() if "=" in z)
    except OSError:
        return {}


def status(*zeilen):
    """Wenige Zeilen für die Einstellungsseite (atomar ersetzt)"""
    text = "\n".join(z[:200] for z in zeilen[:6]) + "\n"
    try:
        neu = STATUS + ".neu"
        with open(neu, "w") as f:
            f.write(text)
        os.replace(neu, STATUS)
    except OSError:
        pass


def token(name):
    """Token aus der Datei (nur diese App kann sie lesen); None, wenn er fehlt"""
    try:
        with open(os.path.join(TOKENS, f"token-{name}")) as f:
            t = f.read().strip()
        return t if re.fullmatch(r"[A-Za-z0-9_]{20,255}", t) else None
    except OSError:
        return None


# ---------------------------------------------------------------------------
# GitHub (REST). Der Token geht nur an die API, nie an Umleitungsziele.
# ---------------------------------------------------------------------------

class GhFehler(Exception):
    def __init__(self, text, status=None):
        super().__init__(text)
        self.status = status


# X-RateLimit-Remaining der letzten Antwort der API (None: unbekannt)
kontingent = [None]


def kontingent_merken(kopf):
    try:
        if kopf is not None and kopf.get("X-RateLimit-Remaining") is not None:
            kontingent[0] = int(kopf.get("X-RateLimit-Remaining"))
    except ValueError:
        pass


def anfrage(pfad, tok, methode="GET", daten=None, roh=False, ziel=None, zeit=60, datei=None, accept=None, max_bytes=None):
    """datei: Inhalt aus dieser Datei senden (Release-Anhang, nur an UPLOADS); accept: anderer
    Accept-Kopf (Release-Anhang laden: application/octet-stream); max_bytes: Grenze beim Laden nach ziel"""
    url = pfad if pfad.startswith("http") else API + pfad
    body = json.dumps(daten).encode() if daten is not None else None
    if datei is not None:
        body = open(datei, "rb")
    req = urllib.request.Request(url, data=body, method=methode)
    req.add_header("Accept", accept or "application/vnd.github+json")
    req.add_header("X-GitHub-Api-Version", "2022-11-28")
    req.add_header("User-Agent", "saalburg-vm-laeufer")
    if datei is not None:
        req.add_header("Content-Type", "application/octet-stream")
        req.add_header("Content-Length", str(os.path.getsize(datei)))
    elif body is not None:
        req.add_header("Content-Type", "application/json")
    if tok and (url.startswith(API + "/") or (datei is not None and url.startswith(UPLOADS + f"/repos/{AUFTRAG_REPO}/releases/"))):
        # nicht weitergeben, wenn GitHub auf den Speicher umleitet (Artefakte, Archive)
        req.add_unredirected_header("Authorization", f"Bearer {tok}")
    try:
        with urllib.request.urlopen(req, timeout=zeit) as r:
            if url.startswith(API + "/"):
                kontingent_merken(r.headers)
            if ziel is not None:
                h = hashlib.sha256()
                n = 0
                with open(ziel, "wb") as f:
                    while True:
                        stueck = r.read(1 << 20)
                        if not stueck:
                            break
                        n += len(stueck)
                        if max_bytes is not None and n > max_bytes:
                            raise GhFehler(f"{pfad}: größer als {max_bytes >> 20} MB")
                        h.update(stueck)
                        f.write(stueck)
                return h.hexdigest()
            inhalt = r.read()
    except urllib.error.HTTPError as e:
        if url.startswith(API + "/"):
            kontingent_merken(e.headers)
        text = e.read(2000).decode(errors="replace")
        raise GhFehler(f"HTTP {e.code} {methode} {pfad}: {text[:300]}", e.code) from None
    except (urllib.error.URLError, OSError) as e:
        raise GhFehler(f"{methode} {pfad}: {e}") from None
    finally:
        if datei is not None:
            body.close()
    if roh:
        return inhalt
    return json.loads(inhalt) if inhalt.strip() else {}


# ---------------------------------------------------------------------------
# Aufträge
# ---------------------------------------------------------------------------

BLOCK_RE = re.compile(r"```vm-laeufer[ \t]*\r?\n(.*?)```", re.S)
ERLAUBT = {"kennung", "ref", "commit", "abbild_lauf", "abbild_artefakt", "abbild_manifest", "abbild_zip_sha256",
           "abbild_release", "abbild_tar_sha256",
           "tests", "parallel", "kerne", "ram", "zeitlimit", "ohne_ssd", "katalog", "rechner",
           "art", "bauabbild_lauf", "bauabbild_artefakt", "bauabbild_manifest", "bauabbild_zip_sha256", "ziel", "neu",
           "bauabbild_release", "bauabbild_tar_sha256", "app", "app_commit", "quelle_release", "quelle_sha256"}
NUR_BAUEN = {"bauabbild_lauf", "bauabbild_artefakt", "bauabbild_manifest", "bauabbild_zip_sha256", "ziel", "neu",
             "bauabbild_release", "bauabbild_tar_sha256"}
NUR_TESTEN = {"abbild_lauf", "abbild_artefakt", "abbild_manifest", "abbild_zip_sha256", "abbild_release", "abbild_tar_sha256",
              "tests", "parallel", "ohne_ssd", "katalog"}
NUR_APP = {"app", "app_commit", "quelle_release", "quelle_sha256"}
ARTEN = ("testen", "bauen", "app-bauen")
APP_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,30}$")
APP_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,127}$")
QUELLE_RE = re.compile(r"^app-quelle-[a-z0-9-]{1,80}$")
BAUABBILD_RELEASE_RE = re.compile(r"^bauabbild-[0-9]{1,20}$")
ABBILD_RELEASE_RE = re.compile(r"^abbild-[0-9]{1,20}$")
RECHNER_RE = re.compile(r"^[a-z0-9-]{1,32}$")


class AuftragFehler(ValueError):
    pass


def auftrag_lesen(text):
    """Block „vm-laeufer“ aus einem Issue-Text: dict mit geprüften Werten"""
    m = BLOCK_RE.search(text or "")
    if not m:
        raise AuftragFehler("kein Block ```vm-laeufer")
    a = {}
    for zeile in m.group(1).splitlines():
        zeile = zeile.strip()
        if not zeile or zeile.startswith("#"):
            continue
        if "=" not in zeile:
            raise AuftragFehler(f"Zeile ohne „=“: {zeile[:60]}")
        k, w = (t.strip() for t in zeile.split("=", 1))
        if k not in ERLAUBT:
            raise AuftragFehler(f"unbekannt: {k}")
        a[k] = w
    art = a.setdefault("art", "testen")
    if art not in ARTEN:
        raise AuftragFehler("art: testen, bauen oder app-bauen")
    verboten = {"testen": NUR_BAUEN | NUR_APP, "bauen": NUR_TESTEN | NUR_APP,
                "app-bauen": NUR_TESTEN | {"ziel"}}[art]
    falsch = sorted(set(a) & verboten)
    if falsch:
        raise AuftragFehler(f"passt nicht zu art = {art}: {', '.join(falsch)}")
    pflicht_art = {"bauen": ("bauabbild_manifest",),
                   "app-bauen": ("bauabbild_manifest", "app", "app_commit", "quelle_release", "quelle_sha256"),
                   "testen": ("abbild_manifest", "tests")}[art]
    for pflicht in ("kennung", "ref", "commit") + pflicht_art:
        if not a.get(pflicht):
            raise AuftragFehler(f"fehlt: {pflicht}")
    if not re.fullmatch(r"[A-Za-z0-9_-]{4,40}", a["kennung"]):
        raise AuftragFehler("kennung ungültig")
    if not NAME_RE.match(a["ref"]) or ".." in a["ref"]:
        raise AuftragFehler("ref ungültig")
    if not HEX40.match(a["commit"]):
        raise AuftragFehler("commit: 40 Hex-Ziffern")
    v = "abbild" if art == "testen" else "bauabbild"
    if art == "app-bauen":
        if not APP_RE.match(a["app"]):
            raise AuftragFehler("app: Kennung der App (a-z, 0-9, -)")
        if not HEX40.match(a["app_commit"]):
            raise AuftragFehler("app_commit: 40 Hex-Ziffern")
        if not QUELLE_RE.match(a["quelle_release"]):
            raise AuftragFehler("quelle_release: Tag app-quelle-…")
        if not HEX64.match(a["quelle_sha256"]):
            raise AuftragFehler("quelle_sha256: SHA-256")
    # (Bau-)Abbild: Release (Bau-Abbild ab 1.11, Abbild ab 1.12) oder Artefakt (ältere Aufträge) – genau eines
    if bool(a.get(f"{v}_release")) == bool(a.get(f"{v}_artefakt")):
        raise AuftragFehler(f"{'Bau-Abbild' if v == 'bauabbild' else 'Abbild'}: {v}_release (mit {v}_tar_sha256) "
                            f"oder {v}_artefakt")
    if a.get(f"{v}_release"):
        if not (BAUABBILD_RELEASE_RE if v == "bauabbild" else ABBILD_RELEASE_RE).match(a[f"{v}_release"]):
            raise AuftragFehler(f"{v}_release: Tag {v}-<lauf>")
        if not HEX64.match(a.get(f"{v}_tar_sha256", "")):
            raise AuftragFehler(f"{v}_tar_sha256: SHA-256")
        if a.get(f"{v}_zip_sha256"):
            raise AuftragFehler(f"{v}_zip_sha256 nur mit {v}_artefakt")
    elif a.get(f"{v}_tar_sha256"):
        raise AuftragFehler(f"{v}_tar_sha256 nur mit {v}_release")
    if (a.get(f"{v}_artefakt") and not a[f"{v}_artefakt"].isdigit()) or not a.get(f"{v}_lauf", "0").isdigit():
        raise AuftragFehler(f"{v}_artefakt/{v}_lauf: Zahl")
    if not HEX64.match(a[f"{v}_manifest"]):
        raise AuftragFehler(f"{v}_manifest: SHA-256")
    if a.get(f"{v}_zip_sha256") and not HEX64.match(a[f"{v}_zip_sha256"]):
        raise AuftragFehler(f"{v}_zip_sha256: SHA-256")
    if art == "testen" and (not TESTS_RE.match(a["tests"]) or len(a["tests"]) > 2000):
        raise AuftragFehler("tests: nur werkzeug/<name>.py [argumente], mit ; getrennt")
    if a.get("ziel", "minipc") not in ("minipc", "qemu"):
        raise AuftragFehler("ziel: minipc oder qemu")
    for k, lo, hi in (("parallel", 1, 3), ("kerne", 0, 8), ("zeitlimit", 1, 240 if art == "testen" else 480)):
        if k in a:
            if not a[k].isdigit() or not lo <= int(a[k]) <= hi:
                raise AuftragFehler(f"{k}: {lo}–{hi}")
    if a.get("ram") and not re.fullmatch(r"\d{3,5}M|\d{1,2}G", a["ram"]):
        raise AuftragFehler("ram: z. B. 3G")
    for k in ("ohne_ssd", "katalog", "neu"):
        if a.get(k, "nein") not in ("ja", "nein"):
            raise AuftragFehler(f"{k}: ja oder nein")
    if "rechner" in a and not RECHNER_RE.match(a["rechner"]):
        raise AuftragFehler("rechner: Name des Rechners (Kleinbuchstaben, Ziffern, -)")
    return a


def ziel_lesen(text):
    """Ziel-Rechner eines Auftrags („rechner = <name>“ im Block), auch wenn der Rest ungültig
    ist; "" = beliebig"""
    m = BLOCK_RE.search(text or "")
    if not m:
        return ""
    for zeile in m.group(1).splitlines():
        k, _, w = zeile.partition("=")
        if k.strip() == "rechner":
            w = w.strip().lower()
            return "" if w in ("", "beliebig", "-") else w
    return ""


def laeufer_kennung():
    """Zufällige Kennung dieses Läufers (bleibt über Neustarts gleich)"""
    try:
        with open(LAEUFER_ID) as f:
            k = f.read().strip()
        if re.fullmatch(r"[0-9a-f]{16}", k):
            return k
    except OSError:
        pass
    k = os.urandom(8).hex()
    with open(LAEUFER_ID + ".neu", "w") as f:
        f.write(k + "\n")
    os.replace(LAEUFER_ID + ".neu", LAEUFER_ID)
    return k


def ansprueche(kommentare, owner):
    """Ansprüche („angenommen“) des Besitzers: [(id, laeufer oder "", rechner oder "")], älteste zuerst"""
    erg = []
    for i, k in enumerate(kommentare):
        if (k.get("user") or {}).get("login") != owner:
            continue
        m = ANSPRUCH_RE.search(k.get("body") or "")
        if m:
            erg.append((k.get("id") or i, m.group(1) or "", m.group(2) or ""))
    return sorted(erg)


def tagebuch():
    try:
        with open(TAGEBUCH) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def tagebuch_setzen(schluessel, wert):
    t = tagebuch()
    t[schluessel] = wert
    # nur die letzten 200 Einträge
    if len(t) > 200:
        for k in list(t)[:-200]:
            t.pop(k)
    neu = TAGEBUCH + ".neu"
    with open(neu, "w") as f:
        json.dump(t, f)
    os.replace(neu, TAGEBUCH)


# ---------------------------------------------------------------------------
# Quelltext und Abbild
# ---------------------------------------------------------------------------

def archiv_passt(t, oben, commit):
    """Ist das GitHub-Archiv t vom Commit? GitHub schreibt (wie git archive) die volle Commit-ID
    in den globalen pax-Kopf („comment“) – das ist maßgeblich. Der Name des obersten Ordners
    (<owner>-<repo>-<sha>) wechselt dagegen zwischen kurzer und voller SHA; ohne pax-Kopf muss
    seine SHA (7–40 Hex-Ziffern) ein Anfang des Commits sein."""
    kommentar = (t.pax_headers or {}).get("comment", "").strip()
    if kommentar:
        return kommentar == commit
    sha = oben.rsplit("-", 1)[-1] if "-" in oben else ""
    return 7 <= len(sha) <= 40 and re.fullmatch(r"[0-9a-f]+", sha) is not None and commit.startswith(sha)


def archiv_entpacken(datei, ziel, commit=None):
    """tar.gz eines GitHub-Archivs ohne die oberste Ebene nach ziel (nur Dateien und Ordner);
    mit commit: muss von diesem Commit sein (archiv_passt)"""
    os.makedirs(ziel, exist_ok=True)
    with tarfile.open(datei, "r:gz") as t:
        mitglieder = []
        oben = None
        for m in t.getmembers():
            teile = m.name.split("/", 1)
            if oben is None:
                oben = teile[0]
                if commit and not archiv_passt(t, oben, commit):
                    k = (t.pax_headers or {}).get("comment", "")
                    raise AuftragFehler(f"Archiv passt nicht zum Commit {commit[:10]} (Ordner {oben}"
                                        + (f", Commit im Archiv {k[:10]}" if k else "") + ")")
            if teile[0] != oben or len(teile) < 2 or not teile[1]:
                continue
            if not (m.isfile() or m.isdir()):
                continue  # keine Links, Geräte
            m.name = teile[1]
            mitglieder.append(m)
        t.extractall(ziel, members=mitglieder, filter="data")


def code_holen(a, tok, ziel, archiv_behalten=False):
    """Quelltext des Commits nach ziel (ohne Links). archiv_behalten: das Archiv bleibt als
    <ziel>.tar.gz liegen (Bau-VM: es geht unverändert, mit Links, nur lesbar in die VM)"""
    datei = ziel + ".tar.gz"
    anfrage(f"/repos/{CODE_REPO}/tarball/{a['commit']}", tok, ziel=datei, zeit=300)
    archiv_entpacken(datei, ziel, a["commit"])
    if not archiv_behalten:
        os.remove(datei)
    return datei


ABBILD_NOETIG = ("bzImage", "stick/osproto/system.sqfs", "stick/EFI/BOOT/BOOTX64.EFI")
BAUABBILD_NOETIG = ("bzImage", "rootfs.sqfs")
BAUABBILD_MAX = 4 << 30  # bauabbild.tar (heute ~0,4 GB), abbild.tar (~0,5 GB)


def manifest_pruefen(ordner, manifest_sha, name="abbild.sha256", noetig=ABBILD_NOETIG):
    """<name> (abbild.sha256 bzw. bauabbild.sha256) muss die erwartete Prüfsumme haben, jede Datei
    darin die ihre; keine Dateien außer den aufgeführten, keine Links. Fehler: AuftragFehler"""
    pfad = os.path.join(ordner, name)
    with open(pfad, "rb") as f:
        inhalt = f.read()
    if hashlib.sha256(inhalt).hexdigest() != manifest_sha:
        raise AuftragFehler(f"{name} hat nicht die Prüfsumme aus dem Auftrag")
    erwartet = {}
    for zeile in inhalt.decode().splitlines():
        summe, _, datei = zeile.partition("  ")
        if not HEX64.match(summe) or not datei or datei.startswith("/") or ".." in datei.split("/"):
            raise AuftragFehler(f"{name}: Zeile ungültig: {zeile[:80]}")
        erwartet[datei] = summe
    gefunden = set()
    for wurzel, ordner_, dateien in os.walk(ordner):
        for d in ordner_ + dateien:
            if os.path.islink(os.path.join(wurzel, d)):
                raise AuftragFehler(f"Link im Abbild: {os.path.relpath(os.path.join(wurzel, d), ordner)}")
        for d in dateien:
            rel = os.path.relpath(os.path.join(wurzel, d), ordner)
            if rel in (name, ".geprueft"):
                continue
            gefunden.add(rel)
            if rel not in erwartet:
                raise AuftragFehler(f"Datei nicht im Manifest: {rel}")
            h = hashlib.sha256()
            with open(os.path.join(wurzel, d), "rb") as f:
                for stueck in iter(lambda: f.read(1 << 20), b""):
                    h.update(stueck)
            if h.hexdigest() != erwartet[rel]:
                raise AuftragFehler(f"Prüfsumme falsch: {rel}")
    fehlt = set(erwartet) - gefunden
    if fehlt:
        raise AuftragFehler(f"fehlt im Abbild: {sorted(fehlt)[:3]}")
    for n in noetig:
        if n not in erwartet:
            raise AuftragFehler(f"Abbild ohne {n}")


def release_laden(a, tok, datei, teil, v="bauabbild"):
    """(Bau-)Abbild aus dem Release <v>_release im Code-Repo (Lese-Token, Umleitung ohne Token): Anhang
    <v>.tar (bauabbild.tar bzw. abbild.tar) mit der Prüfsumme <v>_tar_sha256 aus dem Auftrag, nach teil
    entpackt (nur Dateien und Ordner, keine Pfade nach außen). Geprüft wird danach wie beim Artefakt."""
    name = f"{v}.tar"
    rel = anfrage(f"/repos/{CODE_REPO}/releases/tags/{a[f'{v}_release']}", tok)
    asset = next((x for x in rel.get("assets", []) if x.get("name") == name), None)
    if not asset or not str(asset.get("id", "")).isdigit():
        raise AuftragFehler(f"Release {a[f'{v}_release']} ohne Anhang {name}")
    if (asset.get("size") or 0) > BAUABBILD_MAX:
        raise AuftragFehler(f"{name} größer als 4 GB")
    status(f"Lade {'Bau-Abbild' if v == 'bauabbild' else 'Abbild'} (Release {a[f'{v}_release']}) …")
    summe = anfrage(f"/repos/{CODE_REPO}/releases/assets/{asset['id']}", tok, ziel=datei, zeit=1800,
                    accept="application/octet-stream", max_bytes=BAUABBILD_MAX)
    if summe != a[f"{v}_tar_sha256"]:
        raise AuftragFehler(f"{name} hat nicht die Prüfsumme aus dem Auftrag")
    with tarfile.open(datei) as t:
        mitglieder = []
        for m in t.getmembers():
            if m.name.startswith("/") or ".." in m.name.split("/") or not (m.isfile() or m.isdir()):
                raise AuftragFehler(f"unsicherer Eintrag in {name}: {m.name}")
            mitglieder.append(m)
        t.extractall(teil, members=mitglieder, filter="data")


def abbild_holen(a, tok, v="abbild", noetig=None):
    """Ordner mit geprüftem Abbild (aus dem Zwischenspeicher oder neu geladen); v="bauabbild":
    das Bau-Abbild eines Bau-Auftrags (bauabbild.sha256, bzImage und rootfs.sqfs); noetig: Dateien,
    die darin sein müssen (App-Bau: dazu sysroot.sqfs)"""
    ziel = os.path.join(ABBILDER, ("bau-" if v == "bauabbild" else "") + a[f"{v}_manifest"])
    if os.path.exists(os.path.join(ziel, ".geprueft")):
        for n in noetig or ():
            if not os.path.isfile(os.path.join(ziel, n)):
                raise AuftragFehler(f"Bau-Abbild ohne {n}")
        return ziel
    os.makedirs(ABBILDER, exist_ok=True)
    # Platz: höchstens zwei Abbilder behalten
    alte = sorted((os.path.getmtime(os.path.join(ABBILDER, d)), d) for d in os.listdir(ABBILDER))
    for _, d in alte[:-1]:
        shutil.rmtree(os.path.join(ABBILDER, d), ignore_errors=True)
    zipdatei = os.path.join(ABBILDER, "laden.zip")
    teil = ziel + ".neu"
    shutil.rmtree(teil, ignore_errors=True)
    try:
        if a.get(f"{v}_release"):
            release_laden(a, tok, zipdatei, teil, v)
        else:
            status(("Lade Bau-Abbild" if v == "bauabbild" else "Lade Abbild") + " (Artefakt " + a[f"{v}_artefakt"] + ") …")
            summe = anfrage(f"/repos/{CODE_REPO}/actions/artifacts/{a[f'{v}_artefakt']}/zip", tok, ziel=zipdatei, zeit=1800)
            if a.get(f"{v}_zip_sha256") and summe != a[f"{v}_zip_sha256"]:
                raise AuftragFehler("Artefakt hat nicht die Prüfsumme aus dem Auftrag")
            with zipfile.ZipFile(zipdatei) as z:
                for info in z.infolist():
                    name = info.filename
                    if name.startswith("/") or ".." in name.split("/") or (info.external_attr >> 16) & 0o170000 == 0o120000:
                        raise AuftragFehler(f"unsicherer Eintrag im Artefakt: {name}")
                z.extractall(teil)
        if v == "bauabbild":
            manifest_pruefen(teil, a["bauabbild_manifest"], "bauabbild.sha256", tuple(noetig or BAUABBILD_NOETIG))
        else:
            manifest_pruefen(teil, a["abbild_manifest"])
        if a.get("commit") and v == "abbild":
            try:
                c = open(os.path.join(teil, "commit.txt")).read().strip()
            except OSError:
                c = ""
            if c and c != a["commit"]:
                raise AuftragFehler(f"Abbild ist von Commit {c[:10]}, Auftrag will {a['commit'][:10]}")
        for wurzel, ordner, dateien in os.walk(teil):
            for d in dateien:
                os.chmod(os.path.join(wurzel, d), 0o444)
        open(os.path.join(teil, ".geprueft"), "w").close()
        os.replace(teil, ziel)
        return ziel
    finally:
        if os.path.exists(zipdatei):
            os.remove(zipdatei)
        shutil.rmtree(teil, ignore_errors=True)


# ---------------------------------------------------------------------------
# Lauf
# ---------------------------------------------------------------------------

laufend = None  # subprocess.Popen des Laufs
FRAESE_TEXT = "Fräse läuft – pausiert"
# Angehaltene Prozesse des Laufs (Fräsen-Sperre), für Fortsetzen und Beenden
angehalten = set()


def fraese(z=None):
    """Fräsen-Sperre: eine App meldet „nicht unterbrechen“ (Saalburg schreibt sperre=ja)"""
    return (zustand() if z is None else z).get("sperre") == "ja"


def nachkommen(wurzel):
    """PIDs aller Nachkommen von wurzel (aus /proc/<pid>/stat), ohne wurzel selbst"""
    kinder = {}
    try:
        namen = os.listdir("/proc")
    except OSError:
        return []
    for name in namen:
        if not name.isdigit():
            continue
        try:
            with open(f"/proc/{name}/stat") as f:
                s = f.read()
            ppid = int(s[s.rfind(")") + 2:].split()[1])
        except (OSError, ValueError, IndexError):
            continue
        kinder.setdefault(ppid, []).append(int(name))
    aus, offen = [], [wurzel]
    while offen:
        for k in kinder.get(offen.pop(), []):
            if k not in aus:
                aus.append(k)
                offen.append(k)
    return aus


def _signal(pid, sig):
    try:
        os.kill(pid, sig)
        return True
    except (ProcessLookupError, PermissionError):
        return False


def lauf_anhalten(p):
    """Ganzen Lauf anhalten (SIGSTOP): erst die Sitzung, dann jeden Nachkommen (QEMU und Tests
    können eigene Prozessgruppen haben); wiederholt, bis kein neuer mehr dazukommt"""
    for _ in range(5):
        try:
            os.killpg(p.pid, signal.SIGSTOP)
        except (ProcessLookupError, PermissionError):
            pass
        neu = [x for x in [p.pid] + nachkommen(p.pid) if x not in angehalten]
        for pid in neu:
            if _signal(pid, signal.SIGSTOP):
                angehalten.add(pid)
        if not neu:
            break
        time.sleep(0.1)
    return len(angehalten)


def lauf_fortsetzen(p=None):
    """Angehaltene Prozesse fortsetzen (SIGCONT)"""
    if p is not None:
        try:
            os.killpg(p.pid, signal.SIGCONT)
        except (ProcessLookupError, PermissionError):
            pass
    for pid in sorted(angehalten):
        _signal(pid, signal.SIGCONT)
    angehalten.clear()


def pausen_schreiben(pfad, anzahl, sekunden):
    """Für lauf.py: wie oft und wie lange der Lauf angehalten war (atomar ersetzt)"""
    try:
        with open(pfad + ".neu", "w") as f:
            f.write(f"anzahl={anzahl}\nsekunden={sekunden:.0f}\n")
        os.replace(pfad + ".neu", pfad)
    except OSError:
        pass


def fraese_abwarten(text):
    """Vor dem Start eines Laufs: solange die Fräse läuft, warten. False, wenn die Freigabe endet"""
    gemeldet = False
    while True:
        z = zustand()
        if z.get("freigabe") != "ja" or beenden:
            return False
        if not fraese(z):
            return True
        if not gemeldet:
            sag(f"Fräse läuft – {text} wartet")
            gemeldet = True
        status(f"{FRAESE_TEXT}: {text} wartet", "Startet von selbst, sobald die Fräse fertig ist")
        time.sleep(2)


KVM_GET_API_VERSION = 0xAE00  # _IO(0xAE, 0x00)


def cpu_flags():
    """Flags der ersten CPU aus /proc/cpuinfo (None, wenn nicht lesbar)"""
    try:
        with open("/proc/cpuinfo") as f:
            for zeile in f:
                if zeile.startswith("flags"):
                    return set(zeile.split(":", 1)[1].split())
    except OSError:
        pass
    return None


def kvm_pruefen(geraet=None):
    """(nutzbar, Grund) – öffnet /dev/kvm wirklich und fragt die API-Version ab"""
    geraet = geraet or os.environ.get("VM_LAEUFER_KVM_GERAET") or "/dev/kvm"  # Umgebung: nur Tests
    try:
        fd = os.open(geraet, os.O_RDWR | os.O_CLOEXEC)
    except FileNotFoundError:
        flags = cpu_flags()
        if flags is not None and not flags & {"vmx", "svm"}:
            # Linux löscht vmx aus den Flags, wenn die Firmware VT-x gesperrt hat
            return False, ("der Prozessor meldet keine Virtualisierung – im BIOS/UEFI „Intel Virtualization "
                           "Technology“ (VT-x) einschalten, dann neu starten")
        return False, "/dev/kvm fehlt (Kernel ohne KVM, oder VT-x im BIOS/UEFI aus)"
    except OSError as e:
        try:
            gid = os.stat(geraet).st_gid
        except OSError:
            gid = None
        if gid is not None and gid not in os.getgroups():
            return False, ("kein Zugriff auf /dev/kvm: Recht „Virtuelle Maschinen“ aus oder erst nach dem Start "
                           "des Läufers eingeschaltet")
        return False, f"kein Zugriff auf /dev/kvm ({e.strerror})"
    try:
        version = fcntl.ioctl(fd, KVM_GET_API_VERSION)
    except OSError as e:
        return False, f"/dev/kvm antwortet nicht ({e.strerror})"
    finally:
        os.close(fd)
    if version != 12:
        return False, f"/dev/kvm: unerwartete API-Version {version}"
    return True, "KVM"


def kvm_nutzbar():
    return kvm_pruefen()[0]


def ohne_kvm_erlaubt():
    """Nur für Tests ohne KVM (VM_LAEUFER_TCG=ja): dann rechnen die VMs in TCG"""
    return os.environ.get("VM_LAEUFER_TCG") == "ja"


QEMU_FEHLT = "QEMU fehlt im Paket des VM-Läufers – VM-Läufer im Store neu installieren"
# QEMU im eigenen Paket (qemu/bin, qemu/share/qemu); Umgebung VM_LAEUFER_QEMU: nur Tests
QEMU_ORDNER = os.environ.get("VM_LAEUFER_QEMU") or os.path.join(HIER, "qemu")


def qemu_ordner():
    """Ordner des mitgebrachten QEMU oder None (dann kein QEMU)"""
    w = QEMU_ORDNER
    if os.path.isabs(w) and os.access(os.path.join(w, "bin", "qemu-system-x86_64"), os.X_OK):
        return w
    return None


def qemu_umgebung(env):
    """Umgebung für lauf.py/bauvm.py: eigenes QEMU vorn im PATH, Programm und UEFI-Firmware daraus"""
    w = qemu_ordner()
    if w:
        env["PATH"] = os.path.join(w, "bin") + ":" + env["PATH"]
        env["SAALBURG_QEMU"] = os.path.join(w, "bin", "qemu-system-x86_64")
        fw = os.path.join(w, "share", "qemu")
        if os.path.isfile(os.path.join(fw, "edk2-x86_64-code.fd")):
            env["SAALBURG_OVMF_CODE"] = os.path.join(fw, "edk2-x86_64-code.fd")
            env["SAALBURG_OVMF_VARS"] = os.path.join(fw, "edk2-i386-vars.fd")
    env.pop("SAALBURG_WERKZEUG_QEMU", None)
    return env


def qemu_text():
    return "QEMU: eigenes (Paket)" if qemu_ordner() else "QEMU: FEHLT (Paket ohne qemu/)"


def befehl_bauen(a, z, repo, erg, abbild, tmp):
    parallel = min(int(a.get("parallel", "1")), int(z.get("vms", "1") or 1))
    kerne = int(a.get("kerne", "0")) or int(z.get("kerne", "2") or 2)
    kerne = min(kerne, int(z.get("kerne", "2") or 2))
    ram = a.get("ram") or f"{z.get('ram_mb', '3072')}M"
    lauf = [sys.executable, "-I", os.path.join(repo, "werkzeug", "laeufer", "lauf.py"),
            "--raum", "sandbox", "--wurzel", repo, "--ergebnis", erg, "--ref", a["ref"], "--commit", a["commit"],
            "--tests", a["tests"], "--parallel", str(parallel), "--kerne", str(kerne), "--ram", ram,
            "--zeitlimit", a.get("zeitlimit", "60"), "--kvm", "1" if kvm_nutzbar() else "auto"]
    if a.get("ohne_ssd") == "ja":
        lauf.append("--ohne-ssd")
    sperre = [sys.executable, "-I", os.path.join(HIER, "einsperren.py")]
    for p in ("/usr", "/lib", "/bin", "/sbin", "/etc", "/sys", "/run/netz", os.path.dirname(ZUSTAND), abbild, HIER,
              qemu_ordner()):
        sperre += ["--lesen", p]
    sperre += ["--lesen", "/proc"]
    for p in (os.path.dirname(repo), tmp, "/dev/shm", "/dev/pts"):
        sperre += ["--schreiben", p]
    for p in ("/dev/kvm", "/dev/null", "/dev/zero", "/dev/full", "/dev/random", "/dev/urandom", "/dev/tty", "/dev/ptmx"):
        sperre += ["--geraet", p]
    return sperre + ["--"] + lauf


def bau_befehl(a, z, repo, auftrag_ordner, bauabbild, tmp, quelle=None):
    """bauvm.py aus dem Commit, eingesperrt: lesen System, Bau-Abbild, Zustand; schreiben nur
    Auftragsordner und Zwischenspeicher der Bau-VM (App-Bau: der Zwischenspeicher dieser App;
    quelle: Archiv der App)"""
    app = a.get("app") if a.get("art") == "app-bauen" else None
    cache = os.path.join(APP_CACHE, app) if app else BAU_CACHE
    vms = int(z.get("vms", "1") or 1)
    kerne = int(z.get("kerne_gesamt") or z.get("kerne", "2") or 2)
    if int(a.get("kerne", "0")):
        kerne = min(kerne, int(a["kerne"]))
    # Ein Bau belegt den ganzen Läufer: RAM aller VMs (die Grenze der App reicht dafür)
    ram = vms * int(z.get("ram_mb", "3072") or 3072) + (vms - 1) * 512
    if a.get("ram"):
        w = a["ram"]
        ram = min(ram, int(w[:-1]) * (1024 if w.endswith("G") else 1))
    bauvm = [sys.executable, "-I", os.path.join(repo, "werkzeug", "bauvm", "bauvm.py"), "--bauabbild", bauabbild,
             "--quelle-tar", quelle or repo + ".tar.gz", "--arbeit", os.path.join(auftrag_ordner, "arbeit"), "--cache", cache,
             "--aus", os.path.join(auftrag_ordner, "app" if app else "abbild"), "--bericht", os.path.join(auftrag_ordner, "ergebnis"),
             "--ziel", "app" if app else a.get("ziel", "minipc"), "--kerne", str(max(1, kerne)), "--ram", str(max(1024, ram)),
             "--zeitlimit", a.get("zeitlimit", "240"), "--commit", a["app_commit"] if app else a["commit"],
             "--ref", f"{app}@{a['app_commit'][:10]}" if app else a["ref"], "--kvm", "1" if kvm_nutzbar() else "auto"]
    if app:
        bauvm += ["--app", app, "--sysroot", os.path.join(bauabbild, "sysroot.sqfs")]
    if a.get("neu") == "ja":
        bauvm.append("--neu")
    sperre = [sys.executable, "-I", os.path.join(HIER, "einsperren.py")]
    for p in ("/usr", "/lib", "/bin", "/sbin", "/etc", "/sys", "/run/netz", os.path.dirname(ZUSTAND), bauabbild, HIER,
              qemu_ordner()):
        sperre += ["--lesen", p]
    sperre += ["--lesen", "/proc"]
    for p in (auftrag_ordner, cache, tmp, "/dev/shm", "/dev/pts"):
        sperre += ["--schreiben", p]
    for p in ("/dev/kvm", "/dev/null", "/dev/zero", "/dev/full", "/dev/random", "/dev/urandom", "/dev/tty", "/dev/ptmx"):
        sperre += ["--geraet", p]
    return sperre + ["--"] + bauvm


def bau_fortschritt(erg):
    """Letzte Zeile „==> …“ der Bau-VM (seriell.log), für die Einstellungsseite"""
    try:
        with open(os.path.join(erg, "seriell.log"), "rb") as f:
            f.seek(max(0, os.path.getsize(f.name) - 20000))
            zeilen = [z for z in f.read().decode("utf-8", "replace").splitlines() if "==>" in z or "BAUVM:" in z]
        return zeilen[-1].strip()[:150] if zeilen else "Bau-VM startet …"
    except OSError:
        return "Bau-VM startet …"


def quelle_holen(a, tok, datei):
    """Quelltext einer App (art = app-bauen): Anhang quelle.tar.gz des Releases quelle_release im
    Auftrags-Repo (Auftrags-Token, Umleitung ohne Token), höchstens 1 GB; SHA-256 wie im Auftrag,
    Archiv vom Commit app_commit (pax-Kopf bzw. oberster Ordner wie bei GitHub-Archiven)"""
    rel = anfrage(f"/repos/{AUFTRAG_REPO}/releases/tags/{a['quelle_release']}", tok)
    asset = next((x for x in rel.get("assets", []) if x.get("name") == "quelle.tar.gz"), None)
    if not asset or not str(asset.get("id", "")).isdigit():
        raise AuftragFehler(f"Release {a['quelle_release']} ohne Anhang quelle.tar.gz")
    if (asset.get("size") or 0) > QUELLE_MAX:
        raise AuftragFehler("quelle.tar.gz größer als 1 GB")
    status(f"App-Bau {a['kennung']}: Quelltext {a['app']} ({a['app_commit'][:10]}) …")
    summe = anfrage(f"/repos/{AUFTRAG_REPO}/releases/assets/{asset['id']}", tok, ziel=datei, zeit=1800,
                    accept="application/octet-stream", max_bytes=QUELLE_MAX)
    if summe != a["quelle_sha256"]:
        raise AuftragFehler("quelle.tar.gz hat nicht die Prüfsumme aus dem Auftrag")
    with tarfile.open(datei, "r:gz") as t:
        erster = t.next()
        if erster is None or not archiv_passt(t, erster.name.split("/", 1)[0], a["app_commit"]):
            raise AuftragFehler(f"Quelltext passt nicht zum Commit {a['app_commit'][:10]}")
    return datei


def lauf_ausfuehren(a, z, tok_lesen, auftrag_ordner, tok_auftraege=None):
    """Code und Abbild holen, lauf.py eingesperrt ausführen. (Rückgabe, Ergebnisordner)"""
    global laufend
    shutil.rmtree(auftrag_ordner, ignore_errors=True)
    os.makedirs(auftrag_ordner)
    repo = os.path.join(auftrag_ordner, "saalburg")
    erg = os.path.join(auftrag_ordner, "ergebnis")
    tmp = os.path.join(auftrag_ordner, "tmp")
    os.makedirs(erg)
    os.makedirs(tmp)
    status(f"Auftrag {a['kennung']}: Quelltext {a['ref']} ({a['commit'][:10]}) …")
    app_bau = a.get("art") == "app-bauen"
    bauen = a.get("art") in ("bauen", "app-bauen")
    code_holen(a, tok_lesen, repo, archiv_behalten=a.get("art") == "bauen")
    env = {"PATH": "/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin", "LANG": "C.UTF-8", "TZ": "Europe/Berlin",
           "HOME": auftrag_ordner, "TMPDIR": tmp, "SAALBURG_LAEUFER_ZUSTAND": ZUSTAND,
           "SAALBURG_LAEUFER_PAUSEN": os.path.join(auftrag_ordner, "pausen")}
    qemu_umgebung(env)
    if bauen:
        bauvm_py = os.path.join(repo, "werkzeug", "bauvm", "bauvm.py")
        if not os.path.exists(bauvm_py):
            raise AuftragFehler("werkzeug/bauvm/bauvm.py fehlt in diesem Stand (Zweig auf main bringen)")
        quelle = None
        if app_bau:
            with open(bauvm_py, encoding="utf-8") as f:
                if '"--sysroot"' not in f.read():
                    raise AuftragFehler("bauvm.py dieses Stands baut keine Apps (Zweig auf main bringen)")
            quelle = quelle_holen(a, tok_auftraege, os.path.join(auftrag_ordner, "quelle.tar.gz"))
            os.makedirs(os.path.join(APP_CACHE, a["app"]), exist_ok=True)
        bauabbild = abbild_holen(a, tok_lesen, "bauabbild",
                                 BAUABBILD_NOETIG + ("sysroot.sqfs",) if app_bau else None)
        os.makedirs(BAU_CACHE, exist_ok=True)
        befehl = bau_befehl(a, z, repo, auftrag_ordner, bauabbild, tmp, quelle)
        fortschritt_fn = bau_fortschritt
        status(f"{'App-Bau' if app_bau else 'Bau'} {a['kennung']}: Bau-VM startet …",
               (a["app"] if app_bau else a["ref"])[:180])
    else:
        befehl, fortschritt_fn = None, fortschritt
    if not bauen and (not os.path.exists(os.path.join(repo, "werkzeug", "laeufer", "lauf.py")) or
                      "--raum" not in open(os.path.join(repo, "werkzeug", "laeufer", "lauf.py")).read()):
        raise AuftragFehler("lauf.py dieses Stands kennt --raum sandbox nicht (Zweig auf main bringen)")
    if not bauen:
        befehl = test_vorbereiten(a, z, tok_lesen, repo, erg, tmp, env, auftrag_ordner)
    # Fräse läuft schon: erst danach starten (Code und Abbild sind geholt)
    if not fraese_abwarten(f"{'Bau' if bauen else 'Auftrag'} {a['kennung']}"):
        return 130, erg
    pausen_pfad = env["SAALBURG_LAEUFER_PAUSEN"]
    pausen_n, pausen_s, pause_seit = 0, 0.0, None
    with open(os.path.join(erg, "lauf.log"), "wb") as log:
        laufend = subprocess.Popen(befehl, cwd=repo, env=env, stdout=log, stderr=subprocess.STDOUT,
                                   stdin=subprocess.DEVNULL, start_new_session=True)
        takt = 0
        while laufend.poll() is None:
            time.sleep(1)
            takt += 1
            z2 = zustand()
            if z2.get("freigabe") != "ja":
                break
            # Fräsen-Sperre: Tests anhalten (Bau-VM bricht selbst ab, rc 10 – die Fräse hat Vorrang)
            if not bauen and fraese(z2):
                if pause_seit is None:
                    pause_seit = time.monotonic()
                    pause_uhr = time.strftime("%H:%M")
                    n = lauf_anhalten(laufend)
                    sag(f"Fräse läuft – Auftrag {a['kennung']} angehalten ({n} Prozesse)")
                    takt = 0
                if takt % 5 == 0:
                    status(f"{FRAESE_TEXT}: Auftrag {a['kennung']} angehalten seit {pause_uhr}",
                           "Test-VMs eingefroren, keine neuen Aufträge – geht nach der Fräse von selbst weiter")
                continue
            if pause_seit is not None:
                pausen_n += 1
                pausen_s += time.monotonic() - pause_seit
                pausen_schreiben(pausen_pfad, pausen_n, pausen_s)
                lauf_fortsetzen(laufend)
                sag(f"Fräse fertig – Auftrag {a['kennung']} läuft weiter (Pause {(time.monotonic() - pause_seit) / 60:.1f} min)")
                pause_seit = None
                takt = 0
            if bauen and fraese(z2):
                status(f"{FRAESE_TEXT}: Bau {a['kennung']} wird abgebrochen (die Fräse hat Vorrang)")
                continue
            if takt % 5:
                continue
            stand = fortschritt_fn(erg)
            zusatz = " · Pause" if z2.get("pause") == "ja" else " · niedrige Priorität" if z2.get("prioritaet") == "niedrig" else ""
            status(f"{'Bau' if bauen else 'Auftrag'} {a['kennung']}: {stand}{zusatz}", (a["ref"] if bauen else a["tests"])[:180])
        rc = laufend.poll()
        if rc is None:
            lauf_beenden()
            rc = 130
    laufend = None
    return rc, erg


def test_vorbereiten(a, z, tok_lesen, repo, erg, tmp, env, auftrag_ordner):
    """Abbild holen, bau/ darauf zeigen lassen, Katalog laden; Befehl für lauf.py"""
    abbild = abbild_holen(a, tok_lesen)
    # bau/minipc und bau/programme zeigen auf das geprüfte Abbild (nur lesbar)
    os.makedirs(os.path.join(repo, "bau", "minipc"), exist_ok=True)
    os.symlink(os.path.join(abbild, "bzImage"), os.path.join(repo, "bau", "minipc", "bzImage"))
    os.symlink(os.path.join(abbild, "stick"), os.path.join(repo, "bau", "minipc", "stick"))
    if os.path.isdir(os.path.join(abbild, "programme")):
        os.symlink(os.path.join(abbild, "programme"), os.path.join(repo, "bau", "programme"))
    if a.get("katalog", "ja") == "ja":
        try:
            ziel = os.path.join(auftrag_ordner, "katalog")
            anfrage(KATALOG_ARCHIV, None, ziel=ziel + ".tar.gz", zeit=300)
            archiv_entpacken(ziel + ".tar.gz", ziel)
            os.remove(ziel + ".tar.gz")
            env["KATALOG_REPO"] = ziel
        except (GhFehler, OSError, tarfile.TarError) as fehler:
            sag(f"Katalog nicht geladen ({fehler}) – Tests ohne KATALOG_REPO")
    befehl = befehl_bauen(a, z, repo, erg, abbild, tmp)
    status(f"Auftrag {a['kennung']}: Tests laufen …", a["tests"][:180])
    return befehl


def fortschritt(erg):
    try:
        with open(os.path.join(erg, "ergebnis.json")) as f:
            d = json.load(f)
        fertig = len(d.get("tests", []))
        fehl = sum(1 for t in d["tests"] if t.get("status") != "ok")
        return f"{fertig} Test(s) fertig, {fehl} nicht ok"
    except (OSError, ValueError, KeyError):
        return "startet …"


def lauf_beenden():
    """Lauf beenden: SIGTERM an die Sitzung und alle Nachkommen (auch in eigenen Sitzungen wie
    QEMU), angehaltene fortsetzen, nach 10 s SIGKILL an alles, was noch lebt"""
    global laufend
    if laufend is None or laufend.poll() is not None:
        return
    baum = nachkommen(laufend.pid)
    try:
        os.killpg(laufend.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    for pid in baum:
        _signal(pid, signal.SIGTERM)
    # Angehalten (Fräse): erst fortsetzen, sonst kommt SIGTERM nicht an
    lauf_fortsetzen(laufend)
    try:
        laufend.wait(10)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(laufend.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        laufend.wait()
    for pid in baum + nachkommen(laufend.pid):
        _signal(pid, signal.SIGKILL)


# ---------------------------------------------------------------------------
# Ergebnisse ablegen (Git-Daten-API: ein Commit für alle Dateien)
# ---------------------------------------------------------------------------

def ergebnis_dateien(erg):
    dateien, summe, ausgelassen = [], 0, []
    for wurzel, _, namen in os.walk(erg):
        for n in sorted(namen):
            p = os.path.join(wurzel, n)
            rel = os.path.relpath(p, erg)
            if os.path.islink(p) or n.endswith(".ppm"):
                continue
            g = os.path.getsize(p)
            if g > DATEI_MAX or summe + g > ERGEBNIS_MAX:
                ausgelassen.append(f"{rel} ({g // 1024} KB)")
                continue
            summe += g
            dateien.append((rel, p))
    return dateien, ausgelassen


def ergebnis_hochladen(erg, pfad, tok):
    """Dateien nach <AUFTRAG_REPO>:vm-laeufer-ergebnisse/<pfad>/ – Rückgabe (Anzahl, ausgelassen)"""
    dateien, ausgelassen = ergebnis_dateien(erg)
    if not dateien:
        return 0, ausgelassen
    eintraege = []
    for rel, p in dateien:
        with open(p, "rb") as f:
            blob = anfrage(f"/repos/{AUFTRAG_REPO}/git/blobs", tok, "POST",
                           {"content": base64.b64encode(f.read()).decode(), "encoding": "base64"})
        eintraege.append({"path": f"{pfad}/{rel}", "mode": "100644", "type": "blob", "sha": blob["sha"]})
    for versuch in range(3):
        try:
            ref = anfrage(f"/repos/{AUFTRAG_REPO}/git/ref/heads/{ERGEBNIS_ZWEIG}", tok)
            eltern = [ref["object"]["sha"]]
            basis = anfrage(f"/repos/{AUFTRAG_REPO}/git/commits/{eltern[0]}", tok)["tree"]["sha"]
        except GhFehler as fehler:
            if fehler.status != 404:
                raise
            eltern, basis = [], None
        baum = {"tree": eintraege}
        if basis:
            baum["base_tree"] = basis
        tree = anfrage(f"/repos/{AUFTRAG_REPO}/git/trees", tok, "POST", baum)
        commit = anfrage(f"/repos/{AUFTRAG_REPO}/git/commits", tok, "POST",
                         {"message": f"VM-Läufer: {pfad}", "tree": tree["sha"], "parents": eltern})
        try:
            if eltern:
                anfrage(f"/repos/{AUFTRAG_REPO}/git/refs/heads/{ERGEBNIS_ZWEIG}", tok, "PATCH", {"sha": commit["sha"]})
            else:
                anfrage(f"/repos/{AUFTRAG_REPO}/git/refs", tok, "POST",
                        {"ref": f"refs/heads/{ERGEBNIS_ZWEIG}", "sha": commit["sha"]})
            return len(dateien), ausgelassen
        except GhFehler as fehler:
            if fehler.status not in (409, 422) or versuch == 2:
                raise
            time.sleep(2)  # jemand anderes hat gleichzeitig geschrieben
    return len(dateien), ausgelassen


# ---------------------------------------------------------------------------
# Hauptschleife
# ---------------------------------------------------------------------------

def kommentar(nr, text, tok):
    return anfrage(f"/repos/{AUFTRAG_REPO}/issues/{nr}/comments", tok, "POST", {"body": text})


def anspruch_erheben(nr, text, owner, tok, ich, rechner):
    """Kommentar „angenommen“ als Anspruch schreiben und prüfen. True: dieser Läufer hat den
    Auftrag (ältester Anspruch). False: ein anderer war schneller – eigener Kommentar gelöscht."""
    k = kommentar(nr, f"{MARKE_AN} laeufer={ich} rechner={rechner or '-'} -->\n{text}", tok)
    eigen = k.get("id")
    an = []
    for _ in range(5):
        time.sleep(ANSPRUCH_WARTEN)  # gleichzeitig geschriebene Ansprüche sichtbar werden lassen
        an = ansprueche(anfrage(f"/repos/{AUFTRAG_REPO}/issues/{nr}/comments?per_page=100", tok), owner)
        if eigen is None or any(a[0] == eigen for a in an):
            break
    if an and an[0][1] == ich:
        return True
    if eigen is not None:
        try:
            anfrage(f"/repos/{AUFTRAG_REPO}/issues/comments/{eigen}", tok, "DELETE")
        except GhFehler as fehler:
            sag(f"Anspruch auf #{nr} nicht gelöscht: {fehler}")
    sag(f"Auftrag #{nr}: ein anderer Läufer war schneller")
    return False


def schliessen(nr, tok):
    try:
        anfrage(f"/repos/{AUFTRAG_REPO}/issues/{nr}", tok, "PATCH", {"state": "closed"})
    except GhFehler as fehler:
        sag(f"Issue #{nr} nicht geschlossen: {fehler}")


def fertig_melden(nr, a, rc, text, tok, kopf=""):
    """Kommentar „fertig“ (kopf: weitere Angaben „k=v …“ in der Marke, z. B. release= beim Bau)"""
    kennung = a.get("kennung", "-") if a else "-"
    ich = laeufer_kennung()
    kommentar(nr, f"{MARKE_FERTIG} kennung={kennung} rc={rc} laeufer={ich}{' ' + kopf if kopf else ''} -->\n{text}", tok)
    schliessen(nr, tok)
    tagebuch_setzen(f"{nr}", {"kennung": kennung, "status": "fertig", "rc": rc})


def zusammenfassung(erg):
    try:
        return open(os.path.join(erg, "zusammenfassung.txt")).read().strip()
    except OSError:
        return "(keine Zusammenfassung)"


def kein_test(nr, a, rc_t, text, pfad, tok):
    """Ohne Test fertig melden – mit einer kleinen Datei im Ergebnis-Zweig (legt ihn beim ersten
    Mal an), damit jeder Auftrag dort einen Ordner hat"""
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "zusammenfassung.txt"), "w") as f:
            f.write(text + "\n")
        try:
            ergebnis_hochladen(d, pfad, tok)
            text += f"\nErgebnisse: Zweig `{ERGEBNIS_ZWEIG}`, Ordner `{pfad}/` (1 Datei)"
        except GhFehler as fehler:
            text += f"\nErgebnisse nicht hochgeladen: {fehler}"
    fertig_melden(nr, a, rc_t, text, tok)


def sha256_datei(pfad):
    h = hashlib.sha256()
    with open(pfad, "rb") as f:
        for stueck in iter(lambda: f.read(1 << 20), b""):
            h.update(stueck)
    return h.hexdigest()


def bau_veroeffentlichen(nr, a, ordner, tok):
    """Gebautes Abbild prüfen (Manifest, commit.txt), als abbild.tar packen und mit abbild.sha256
    als Anhang eines Releases im Auftrags-Repo ablegen. Rückgabe (tag, manifest, tar_sha256)"""
    abbild = os.path.join(ordner, "abbild")
    manifest = sha256_datei(os.path.join(abbild, "abbild.sha256"))
    manifest_pruefen(abbild, manifest, "abbild.sha256",
                     ABBILD_NOETIG if a.get("ziel", "minipc") == "minipc" else ("bzImage",))
    try:
        c = open(os.path.join(abbild, "commit.txt")).read().strip()
    except OSError:
        c = ""
    if c != a["commit"]:
        raise AuftragFehler(f"commit.txt des Baus ({c[:10]}) passt nicht zum Auftrag")
    tar = os.path.join(ordner, "abbild.tar")

    def neutral(info):
        info.uid = info.gid = 0
        info.uname = info.gname = "root"
        info.mtime = 0
        return info
    dateien = sorted(os.path.relpath(os.path.join(w, d), abbild) for w, _, ds in os.walk(abbild) for d in ds)
    with tarfile.open(tar, "w", format=tarfile.PAX_FORMAT) as t:
        for rel in dateien:
            t.add(os.path.join(abbild, rel), arcname=rel, recursive=False, filter=neutral)
    tar_sha = sha256_datei(tar)
    tag = f"vm-bau-{nr}-{a['kennung']}"
    status(f"Bau {a['kennung']}: lade Abbild hoch ({os.path.getsize(tar) // 2**20} MB) …")
    rel = anfrage(f"/repos/{AUFTRAG_REPO}/releases", tok, "POST",
                  {"tag_name": tag, "name": f"Bau {a['ref']} ({a['commit'][:10]})", "prerelease": True,
                   "body": f"Bau-Auftrag #{nr} (VM-Läufer): abbild.tar, Manifest abbild.sha256 {manifest}, "
                           f"SHA-256 von abbild.tar {tar_sha}."})
    ziel = (rel.get("upload_url") or "").split("{", 1)[0]
    if not ziel.startswith(UPLOADS + f"/repos/{AUFTRAG_REPO}/releases/"):
        raise GhFehler(f"unerwartete Adresse zum Hochladen: {ziel[:120]}")
    for name, pfad in (("abbild.sha256", os.path.join(abbild, "abbild.sha256")), ("abbild.tar", tar)):
        anfrage(f"{ziel}?name={name}", tok, "POST", datei=pfad, zeit=3600)
    return tag, manifest, tar_sha


def app_pruefen(app, manifest, kennung):
    """Ergebnis eines App-Baus gegen app.sha256: jede Datei mit ihrer Prüfsumme, keine weiteren,
    keine Links, erlaubte Namen, app.conf mit dieser Kennung. Rückgabe Version; Fehler: AuftragFehler"""
    erwartet = {}
    with open(manifest, encoding="utf-8") as f:
        for zeile in f.read().splitlines():
            summe, _, datei = zeile.partition("  ")
            if not HEX64.match(summe) or not datei or datei.startswith("/") or ".." in datei.split("/"):
                raise AuftragFehler(f"app.sha256: Zeile ungültig: {zeile[:80]}")
            erwartet[datei] = summe
    gefunden = set()
    for wurzel, ordner, dateien in os.walk(app):
        for d in ordner + dateien:
            p = os.path.join(wurzel, d)
            if os.path.islink(p) or not (os.path.isfile(p) or os.path.isdir(p)):
                raise AuftragFehler(f"im App-Ordner nur Dateien und Ordner: {os.path.relpath(p, app)}")
            if not APP_NAME_RE.match(d):
                raise AuftragFehler(f"Name nicht erlaubt: {os.path.relpath(p, app)}")
        for d in dateien:
            rel = os.path.relpath(os.path.join(wurzel, d), app)
            if erwartet.get(rel) != sha256_datei(os.path.join(wurzel, d)):
                raise AuftragFehler(f"Datei passt nicht zu app.sha256: {rel}")
            gefunden.add(rel)
    if set(erwartet) - gefunden:
        raise AuftragFehler(f"fehlt im App-Ordner: {sorted(set(erwartet) - gefunden)[:3]}")
    werte = {}
    try:
        with open(os.path.join(app, "app.conf"), encoding="utf-8") as f:
            for z in f:
                k, _, w = z.partition("=")
                werte.setdefault(k.strip(), w.strip())
    except OSError:
        raise AuftragFehler("app.conf fehlt") from None
    if werte.get("kennung") != kennung:
        raise AuftragFehler(f"app.conf nennt nicht die Kennung {kennung}")
    return werte.get("version", "")


def app_veroeffentlichen(nr, a, ordner, erg, tok):
    """Gebaute App prüfen (app.sha256), als app.tar packen und mit app.sha256 als Anhang eines
    Releases im Auftrags-Repo ablegen. Rückgabe (tag, manifest, tar_sha256, version)"""
    app = os.path.join(ordner, "app")
    man = os.path.join(erg, "app.sha256")
    manifest = sha256_datei(man)
    version = app_pruefen(app, man, a["app"])
    tar = os.path.join(ordner, "app.tar")

    def neutral(info):
        info.uid = info.gid = 0
        info.uname = info.gname = "root"
        info.mtime = 0
        info.mode = 0o755 if info.mode & 0o111 or info.isdir() else 0o644
        return info
    eintraege = sorted(os.path.relpath(os.path.join(w, d), app) for w, ds, fs in os.walk(app) for d in ds + fs)
    with tarfile.open(tar, "w", format=tarfile.PAX_FORMAT) as t:
        for rel in eintraege:
            t.add(os.path.join(app, rel), arcname=rel, recursive=False, filter=neutral)
    tar_sha = sha256_datei(tar)
    tag = f"vm-app-{nr}-{a['app']}"
    status(f"App-Bau {a['kennung']}: lade {a['app']} hoch ({os.path.getsize(tar) // 2**20} MB) …")
    rel = anfrage(f"/repos/{AUFTRAG_REPO}/releases", tok, "POST",
                  {"tag_name": tag, "name": f"App-Bau {a['app']} {version} ({a['app_commit'][:10]})", "prerelease": True,
                   "body": f"App-Bau-Auftrag #{nr} (VM-Läufer): app.tar (Inhalt von apps/{a['app']}/), Manifest "
                           f"app.sha256 {manifest}, SHA-256 von app.tar {tar_sha}."})
    ziel = (rel.get("upload_url") or "").split("{", 1)[0]
    if not ziel.startswith(UPLOADS + f"/repos/{AUFTRAG_REPO}/releases/"):
        raise GhFehler(f"unerwartete Adresse zum Hochladen: {ziel[:120]}")
    for name, pfad in (("app.sha256", man), ("app.tar", tar)):
        anfrage(f"{ziel}?name={name}", tok, "POST", datei=pfad, zeit=3600)
    return tag, manifest, tar_sha, version


def auftrag_bearbeiten(issue, owner, tok_lesen, tok_auftraege):
    nr = issue["number"]
    z = zustand()
    rechner = z.get("rechner", "")
    ich = laeufer_kennung()
    try:
        a = auftrag_lesen(issue.get("body") or "")
    except AuftragFehler as fehler:
        if anspruch_erheben(nr, "angenommen: Auftrag prüfen", owner, tok_auftraege, ich, rechner):
            fertig_melden(nr, None, "auftrag", f"Auftrag nicht lesbar: {fehler}", tok_auftraege)
        return
    pfad = f"{nr}-{a['kennung']}"
    if not qemu_ordner():
        # Kein QEMU (ab 1.8 kein Rückfall aufs System): Aufträge für diesen Rechner mit Grund
        # ablehnen, Aufträge ohne Ziel einem anderen Läufer lassen
        if rechner and ziel_lesen(issue.get("body") or "") == rechner and \
                anspruch_erheben(nr, f"angenommen auf {rechner}: {QEMU_FEHLT}", owner, tok_auftraege, ich, rechner):
            tagebuch_setzen(f"{nr}", {"kennung": a["kennung"], "status": "laeuft"})
            kein_test(nr, a, "qemu", f"Kein {'Bau' if a.get('art') in ('bauen', 'app-bauen') else 'Test'}: {QEMU_FEHLT}",
                      pfad, tok_auftraege)
        return
    kvm, grund = kvm_pruefen()
    kvm_text = "ja" if kvm else ("NEIN (TCG, langsam – nur Test)" if ohne_kvm_erlaubt() else f"NEIN: {grund}")
    bauen = a.get("art") in ("bauen", "app-bauen")
    app_bau = a.get("art") == "app-bauen"
    if app_bau:
        was = (f"App-Bau {a['app']} ({a['app_commit'][:10]}) mit Saalburg {a['ref']} ({a['commit'][:10]}), KVM {kvm_text}, "
               f"eine Bau-VM mit bis zu {z.get('kerne_gesamt') or z.get('kerne', '?')} Kern(en)")
    elif bauen:
        was = (f"Bau {a['ref']} ({a['commit'][:10]}), KVM {kvm_text}, eine Bau-VM mit bis zu "
               f"{z.get('kerne_gesamt') or z.get('kerne', '?')} Kern(en)")
    else:
        was = (f"{a['ref']} ({a['commit'][:10]}), KVM {kvm_text}, bis zu {z.get('vms', '?')} VM(s) mit je "
               f"{z.get('kerne', '?')} Kern(en) und {int(z.get('ram_mb', '0')) // 1024} GB")
    if not anspruch_erheben(nr, f"angenommen{' auf ' + rechner if rechner else ''}: {was}", owner, tok_auftraege, ich, rechner):
        return
    tagebuch_setzen(f"{nr}", {"kennung": a["kennung"], "status": "laeuft"})
    if not kvm and not ohne_kvm_erlaubt():
        # Nicht still in TCG rechnen: ohne KVM wären die Tests viel zu langsam
        kein_test(nr, a, "kvm", f"Kein {'Bau' if bauen else 'Test'}: KVM nicht nutzbar – {grund}", pfad, tok_auftraege)
        return
    ordner = os.path.join(ARBEIT, "auftrag")
    try:
        rc, erg = lauf_ausfuehren(a, z, tok_lesen, ordner, tok_auftraege)
    except (AuftragFehler, GhFehler, OSError, tarfile.TarError, zipfile.BadZipFile) as fehler:
        shutil.rmtree(ordner, ignore_errors=True)
        kein_test(nr, a, "fehler", f"Kein {'Bau' if bauen else 'Test'}: {fehler}", pfad, tok_auftraege)
        return
    kopf = ""
    if bauen and rc == 10:
        text = "abgebrochen: Fräse aktiv (Fräsen-Sperre) – die Fräse hat Vorrang\n```\n" + zusammenfassung(erg) + "\n```"
        rc_t = "fraese"
    elif rc == 130 or zustand().get("freigabe") != "ja":
        text = "abgebrochen: Freigabe beendet\n```\n" + zusammenfassung(erg) + "\n```"
        rc_t = "aus"
    elif rc == 125:
        text = "Kein Test: Landlock nicht verfügbar (einsperren.py)"
        rc_t = "fehler"
    else:
        text = "```\n" + zusammenfassung(erg) + "\n```"
        rc_t = str(rc)
    if app_bau and rc_t == "0":
        try:
            tag, manifest, tar_sha, version = app_veroeffentlichen(nr, a, ordner, erg, tok_auftraege)
            kopf = (f"art=app-bauen release={tag} manifest={manifest} tar_sha256={tar_sha} app={a['app']}"
                    + (f" version={version}" if re.fullmatch(r"[A-Za-z0-9._+-]{1,40}", version or "") else ""))
            text += (f"\nApp: Release `{tag}` (app.tar, app.sha256), Manifest {manifest}, "
                     f"SHA-256 von app.tar {tar_sha}")
        except (AuftragFehler, GhFehler, OSError, tarfile.TarError) as fehler:
            rc_t = "fehler"
            text += f"\nApp nicht abgelegt: {fehler}"
    elif bauen and rc_t == "0":
        try:
            tag, manifest, tar_sha = bau_veroeffentlichen(nr, a, ordner, tok_auftraege)
            kopf = f"art=bauen release={tag} manifest={manifest} tar_sha256={tar_sha}"
            text += (f"\nAbbild: Release `{tag}` (abbild.tar, abbild.sha256), Manifest {manifest}, "
                     f"SHA-256 von abbild.tar {tar_sha}")
        except (AuftragFehler, GhFehler, OSError, tarfile.TarError) as fehler:
            rc_t = "fehler"
            text += f"\nAbbild nicht abgelegt: {fehler}"
    try:
        n, ausgelassen = ergebnis_hochladen(erg, pfad, tok_auftraege)
        text += f"\nErgebnisse: Zweig `{ERGEBNIS_ZWEIG}`, Ordner `{pfad}/` ({n} Dateien)"
        if ausgelassen:
            text += "\nZu groß, nicht hochgeladen: " + ", ".join(ausgelassen[:10])
    except GhFehler as fehler:
        text += f"\nErgebnisse nicht hochgeladen: {fehler}"
    fertig_melden(nr, a, rc_t, text, tok_auftraege, kopf)
    shutil.rmtree(ordner, ignore_errors=True)


def passt(issue):
    """Offenes Issue (kein PR) mit Label vm-laeufer"""
    return (isinstance(issue, dict) and issue.get("state") == "open" and "pull_request" not in issue
            and any((l.get("name") if isinstance(l, dict) else l) == LABEL for l in issue.get("labels") or []))


def suche_laden():
    try:
        with open(SUCHE) as f:
            s = json.load(f)
        if isinstance(s, dict):
            return s
    except (OSError, ValueError):
        pass
    return {}


def suche_speichern(s):
    try:
        with open(SUCHE + ".neu", "w") as f:
            json.dump(s, f)
        os.replace(SUCHE + ".neu", SUCHE)
    except OSError:
        pass


# Zuletzt: Liste gestört bzw. Issues, die nur einzeln gefunden wurden (für die Statuszeile)
suche_stand = {"liste_fehler": "", "direkt": []}


def direkt_suchen(tok, bekannt):
    """Neue Nummern einzeln abfragen und früher einzeln gefundene, die die Liste noch nicht zeigt,
    erneut lesen. Rückgabe: passende Issues, die nicht in der Liste waren."""
    s = suche_laden()
    direkt = [n for n in s.get("direkt", []) if isinstance(n, int)]
    # Ausgangspunkt: gemerkte Nummer, Liste, früher bearbeitete Aufträge (Tagebuch)
    hoechste = max([int(s.get("hoechste", 0) or 0)] + list(bekannt) + [int(k) for k in tagebuch() if str(k).isdigit()])
    if not s.get("geprueft"):
        try:
            alle = anfrage(f"/repos/{AUFTRAG_REPO}/issues?state=all&sort=created&direction=desc&per_page=1", tok)
            if alle:
                hoechste = max(hoechste, int(alle[0]["number"]))
            s["geprueft"] = 1
        except (GhFehler, KeyError, TypeError, ValueError):
            pass
    gefunden = {}
    if kontingent[0] is None or kontingent[0] >= KONTINGENT_RESERVE:
        n = hoechste + 1
        fehlt = 0
        for _ in range(SUCHE_MAX):
            try:
                issue = anfrage(f"/repos/{AUFTRAG_REPO}/issues/{n}", tok)
            except GhFehler as fehler:
                if fehler.status == 410:  # gelöscht: Nummer ist vergeben
                    hoechste, fehlt = n, 0
                    n += 1
                    continue
                if fehler.status != 404:
                    break
                fehlt += 1
                if fehlt >= 2:
                    break
                n += 1
                continue
            hoechste, fehlt = n, 0
            if passt(issue) and n not in bekannt and n not in direkt:
                direkt.append(n)
                gefunden[n] = issue
                sag(f"Auftrag #{n}: nur einzeln gefunden (nicht in der Issue-Liste)")
            n += 1
    erg, bleiben = [], []
    for n in direkt:
        if n in bekannt:
            continue
        issue = gefunden.get(n)
        if issue is None:
            try:
                issue = anfrage(f"/repos/{AUFTRAG_REPO}/issues/{n}", tok)
            except GhFehler as fehler:
                if fehler.status not in (404, 410):
                    bleiben.append(n)
                continue
        if passt(issue):
            bleiben.append(n)
            erg.append(issue)
    s["hoechste"] = hoechste
    s["direkt"] = bleiben[-50:]
    suche_speichern(s)
    suche_stand["direkt"] = list(s["direkt"])
    return erg


def offene_auftraege(owner, tok, rechner=""):
    """Offene Issues mit Label vm-laeufer vom Besitzer, ohne „fertig“-Kommentar, für diesen Rechner
    (Ziel = rechner oder kein Ziel) und von keinem anderen Läufer angenommen. Quelle: die Issue-Liste
    und die Einzelabfrage neuer Nummern (die Liste kann bei Störungen hinterherhinken)."""
    try:
        issues = anfrage(f"/repos/{AUFTRAG_REPO}/issues?labels={LABEL}&state=open&sort=created&direction=asc&per_page=20", tok)
        suche_stand["liste_fehler"] = ""
    except GhFehler as fehler:
        if fehler.status == 401:
            raise
        sag(f"Issue-Liste: {str(fehler)[:120]} – suche einzeln")
        suche_stand["liste_fehler"] = f"HTTP {fehler.status}" if fehler.status else "Netz"
        issues = []
    issues = [i for i in issues if isinstance(i, dict) and "pull_request" not in i]
    issues = issues + direkt_suchen(tok, {i["number"] for i in issues})
    issues.sort(key=lambda i: i["number"])
    ich = laeufer_kennung()
    for issue in issues:
        if "pull_request" in issue or (issue.get("user") or {}).get("login") != owner:
            continue
        ziel = ziel_lesen(issue.get("body") or "")
        if ziel and ziel != rechner:
            continue  # für einen anderen Rechner
        kommentare = anfrage(f"/repos/{AUFTRAG_REPO}/issues/{issue['number']}/comments?per_page=100", tok)
        eigene = [k for k in kommentare if (k.get("user") or {}).get("login") == owner]
        if any(MARKE_FERTIG in (k.get("body") or "") for k in eigene):
            continue
        an = ansprueche(kommentare, owner)
        if an:
            erster = an[0][1]
            # schon angenommen, aber nicht fertig: von diesem Läufer (oder einem älteren Stand
            # ohne Kennung, der hier lief) → lief, als der Läufer endete; sonst gehört er einem anderen
            unserer = erster == ich or (not erster and str(issue["number"]) in tagebuch())
            if unserer:
                fertig_melden(issue["number"], None, "aus", "abgebrochen: Läufer wurde beendet (Freigabe zu Ende oder Neustart)", tok)
            continue
        yield issue


beenden = False
NEUSTART_MARKE = os.path.join(HOME, "neustart-kvm")


def neustart_erlaubt():
    """Höchstens ein Neustart wegen des Rechts je 10 Minuten (keine Schleife, falls es trotz
    Neustart nicht greift)"""
    try:
        if time.time() - os.path.getmtime(NEUSTART_MARKE) < 600:
            return False
    except OSError:
        pass
    try:
        open(NEUSTART_MARKE, "w").close()
    except OSError:
        return False
    return True


def signal_term(*_):
    global beenden
    beenden = True
    lauf_beenden()


def main():
    signal.signal(signal.SIGTERM, signal_term)
    signal.signal(signal.SIGINT, signal_term)
    os.makedirs(ARBEIT, exist_ok=True)
    kvm, grund = kvm_pruefen()
    sag(f"VM-Läufer startet (Aufträge: {AUFTRAG_REPO}, Code: {CODE_REPO}, KVM {'ja' if kvm else 'nein: ' + grund}, {qemu_text()})")
    owner = None
    naechste = 0.0
    while not beenden:
        z = zustand()
        if z.get("freigabe") != "ja":
            sag("Freigabe beendet")
            break
        if fraese(z):
            status(FRAESE_TEXT, "Eine App meldet „nicht unterbrechen“ – keine neuen Aufträge; geht danach von selbst weiter")
            time.sleep(2)
            continue
        if z.get("pause") == "ja":
            status("Pause: jemand arbeitet am Rechner – keine neuen Aufträge")
            time.sleep(3)
            continue
        kvm, grund = kvm_pruefen()
        if not kvm and z.get("kvm") == "ja" and "Recht" in grund and neustart_erlaubt():
            # Recht „Virtuelle Maschinen“ nach dem Start eingeschaltet: Gruppe und Landlock-Regel
            # bekommt die App nur beim Start – beenden, Saalburg startet sie (nach 30 s) neu
            sag("Recht „Virtuelle Maschinen“ ist jetzt an – Neustart, damit es gilt")
            status("Recht „Virtuelle Maschinen“ eingeschaltet – der Läufer startet neu …")
            return 0
        tok_lesen, tok_auftraege = token("lesen"), token("auftraege")
        if not tok_lesen or not tok_auftraege:
            status("Token fehlt: " + ", ".join(n for n, t in (("Code lesen", tok_lesen), ("Aufträge", tok_auftraege)) if not t),
                   "Einstellungen → Apps & Rechte → VM-Läufer")
            time.sleep(5)
            continue
        if time.time() < naechste:
            time.sleep(1)
            continue
        naechste = time.time() + ABFRAGE_S
        try:
            if owner is None:
                owner = anfrage("/user", tok_auftraege)["login"]
            gefunden = False
            for issue in offene_auftraege(owner, tok_auftraege, z.get("rechner", "")):
                if fraese():
                    break  # Sperre kam während der Suche: nichts annehmen
                if not qemu_ordner() and not (z.get("rechner") and ziel_lesen(issue.get("body") or "") == z.get("rechner")):
                    continue  # ohne QEMU: Aufträge ohne Ziel anderen Läufern lassen
                gefunden = True
                sag(f"Auftrag #{issue['number']}: {issue.get('title', '')[:80]}")
                auftrag_bearbeiten(issue, owner, tok_lesen, tok_auftraege)
                naechste = 0.0
                break
            if not gefunden:
                hinweis = []
                if suche_stand["liste_fehler"]:
                    hinweis.append(f"GitHub: Issue-Liste gestört ({suche_stand['liste_fehler']}) – Aufträge werden einzeln gesucht")
                elif suche_stand["direkt"]:
                    hinweis.append("GitHub: Issue-Liste hinkt hinterher – einzeln gefunden: "
                                   + ", ".join(f"#{n}" for n in suche_stand["direkt"][:5]))
                if not qemu_ordner():
                    status(f"OHNE QEMU – nimmt keine Aufträge an: {QEMU_FEHLT}",
                           f"zuletzt nach Aufträgen gesehen {time.strftime('%H:%M')}", *hinweis)
                elif kvm:
                    status(f"Bereit – KVM, Rechner {z.get('rechner') or 'beliebig'}, zuletzt nach Aufträgen gesehen {time.strftime('%H:%M')}"
                           + (" · niedrige Priorität" if z.get("prioritaet") == "niedrig" else ""), *hinweis)
                else:
                    status(f"OHNE KVM – nimmt keine Tests an: {grund}",
                           f"zuletzt nach Aufträgen gesehen {time.strftime('%H:%M')}", *hinweis)
        except GhFehler as fehler:
            sag(f"GitHub: {fehler}")
            status(f"GitHub nicht erreichbar oder Token ohne Recht: {str(fehler)[:120]}")
            if fehler.status == 401:
                owner = None
    status("beendet")
    return 0


if __name__ == "__main__":
    sys.exit(main())
