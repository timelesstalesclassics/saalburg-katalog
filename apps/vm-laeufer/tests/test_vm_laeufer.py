"""Tests des VM-Läufers ohne Saalburg und ohne GitHub: Aufträge lesen, Abbild prüfen,
Archive entpacken, Landlock (einsperren.py) und ein ganzer Auftrag gegen eine
nachgebildete GitHub-API (Token nie an Umleitungsziele).

  python3 -m unittest discover -s apps/vm-laeufer/tests
"""
import base64
import hashlib
import http.server
import io
import json
import re
import os
import subprocess
import sys
import tarfile
import tempfile
import threading
import unittest
import zipfile

HIER = os.path.dirname(os.path.abspath(__file__))
APP = os.path.dirname(HIER)
sys.path.insert(0, APP)
import einsperren  # noqa: E402
import vm_laeufer as vl  # noqa: E402

COMMIT = "0123456789abcdef0123456789abcdef01234567"
APP_COMMIT = "fedcba9876543210fedcba9876543210fedcba98"


def vl_lesen(pfad):
    try:
        with open(pfad, encoding="utf-8") as f:
            return f.read()
    except OSError:
        return ""


def block(**w):
    werte = {"kennung": "abc123def0", "ref": "vm-laeufer", "commit": COMMIT, "abbild_lauf": "77",
             "abbild_artefakt": "4242", "abbild_manifest": "0" * 64, "tests": "werkzeug/test_a.py; werkzeug/test_b.py --x",
             "parallel": "2"}
    werte.update(w)
    werte = {k: v for k, v in werte.items() if v is not None}
    return "Auftrag\n\n```vm-laeufer\n" + "".join(f"{k} = {v}\n" for k, v in werte.items()) + "```\n"


class AuftragLesen(unittest.TestCase):
    def test_gueltig(self):
        a = vl.auftrag_lesen(block())
        self.assertEqual(a["commit"], COMMIT)
        self.assertEqual(a["parallel"], "2")

    def test_ungueltig(self):
        for falsch in ({"commit": "abc"}, {"tests": "werkzeug/x.py && rm -rf /"}, {"parallel": "9"},
                       {"ref": "../x"}, {"abbild_manifest": "zz"}, {"ram": "viel"}, {"kennung": None}):
            with self.subTest(falsch=falsch):
                with self.assertRaises(vl.AuftragFehler):
                    vl.auftrag_lesen(block(**falsch))
        with self.assertRaises(vl.AuftragFehler):
            vl.auftrag_lesen(block() .replace("parallel = 2", "geheim = 1"))
        with self.assertRaises(vl.AuftragFehler):
            vl.auftrag_lesen("kein Block")

    def test_bauen(self):
        a = vl.auftrag_lesen(bau_block())
        self.assertEqual((a["art"], a["ziel"], a["zeitlimit"], a["neu"]), ("bauen", "minipc", "300", "ja"))
        self.assertEqual(vl.auftrag_lesen(block())["art"], "testen")
        for falsch in ({"art": "loeschen"}, {"ziel": "windows"}, {"bauabbild_manifest": "zz"}, {"bauabbild_artefakt": None},
                       {"tests": "werkzeug/test_a.py"}, {"abbild_artefakt": "1"}, {"zeitlimit": "999"}, {"neu": "vielleicht"}):
            with self.subTest(falsch=falsch):
                with self.assertRaises(vl.AuftragFehler):
                    vl.auftrag_lesen(bau_block(**falsch))
        with self.assertRaises(vl.AuftragFehler):  # Bau-Angaben in einem Testauftrag
            vl.auftrag_lesen(block(bauabbild_manifest="0" * 64))

    def test_bauabbild_release(self):
        """Ab 1.11: Bau-Abbild aus einem Release (bauabbild_release + bauabbild_tar_sha256) statt Artefakt"""
        rel = {"bauabbild_artefakt": None, "bauabbild_release": "bauabbild-88", "bauabbild_tar_sha256": "2" * 64}
        a = vl.auftrag_lesen(bau_block(**rel))
        self.assertEqual((a["bauabbild_release"], a["bauabbild_tar_sha256"]), ("bauabbild-88", "2" * 64))
        self.assertEqual(vl.auftrag_lesen(app_block(**rel))["bauabbild_release"], "bauabbild-88")
        for falsch in ({"bauabbild_artefakt": "5151"},                 # beides
                       {"bauabbild_tar_sha256": None},                 # Release ohne Prüfsumme
                       {"bauabbild_tar_sha256": "zz"},
                       {"bauabbild_release": "vm-bau-1-x"},            # fremder Tag
                       {"bauabbild_release": "bauabbild-88/../x"},
                       {"bauabbild_zip_sha256": "3" * 64}):            # Zip-Prüfsumme gehört zum Artefakt
            with self.subTest(falsch=falsch):
                with self.assertRaises(vl.AuftragFehler):
                    vl.auftrag_lesen(bau_block(**dict(rel, **falsch)))
        with self.assertRaises(vl.AuftragFehler):  # weder Release noch Artefakt
            vl.auftrag_lesen(bau_block(bauabbild_artefakt=None))
        with self.assertRaises(vl.AuftragFehler):  # tar-Prüfsumme ohne Release
            vl.auftrag_lesen(bau_block(bauabbild_tar_sha256="2" * 64))
        with self.assertRaises(vl.AuftragFehler):  # Bau-Abbild-Angaben in einem Testauftrag
            vl.auftrag_lesen(block(bauabbild_release="bauabbild-88"))

    def test_abbild_release(self):
        """Ab 1.12: Abbild eines Testauftrags aus einem Release (abbild_release + abbild_tar_sha256) statt Artefakt"""
        rel = {"abbild_artefakt": None, "abbild_release": "abbild-77", "abbild_tar_sha256": "2" * 64}
        a = vl.auftrag_lesen(block(**rel))
        self.assertEqual((a["abbild_release"], a["abbild_tar_sha256"]), ("abbild-77", "2" * 64))
        for falsch in ({"abbild_artefakt": "4242"},                    # beides
                       {"abbild_tar_sha256": None},                    # Release ohne Prüfsumme
                       {"abbild_tar_sha256": "zz"},
                       {"abbild_release": "bauabbild-77"},             # fremder Tag
                       {"abbild_release": "vm-bau-1-x"},
                       {"abbild_release": "abbild-77/../x"},
                       {"abbild_zip_sha256": "3" * 64}):               # Zip-Prüfsumme gehört zum Artefakt
            with self.subTest(falsch=falsch):
                with self.assertRaises(vl.AuftragFehler):
                    vl.auftrag_lesen(block(**dict(rel, **falsch)))
        with self.assertRaises(vl.AuftragFehler):  # weder Release noch Artefakt
            vl.auftrag_lesen(block(abbild_artefakt=None))
        with self.assertRaises(vl.AuftragFehler):  # tar-Prüfsumme ohne Release
            vl.auftrag_lesen(block(abbild_tar_sha256="2" * 64))
        with self.assertRaises(vl.AuftragFehler):  # Abbild-Angaben in einem Bau-Auftrag
            vl.auftrag_lesen(bau_block(abbild_release="abbild-77"))

    def test_app_bauen(self):
        a = vl.auftrag_lesen(app_block())
        self.assertEqual((a["art"], a["app"], a["app_commit"]), ("app-bauen", "probe-app", APP_COMMIT))
        for falsch in ({"app": "../x"}, {"app": "Gross"}, {"app_commit": "abc"}, {"quelle_release": "vm-bau-1-x"},
                       {"quelle_sha256": "zz"}, {"quelle_release": None}, {"ziel": "minipc"}, {"tests": "werkzeug/test_a.py"},
                       {"bauabbild_artefakt": None}):
            with self.subTest(falsch=falsch):
                with self.assertRaises(vl.AuftragFehler):
                    vl.auftrag_lesen(app_block(**falsch))
        for andere in (bau_block(app="probe-app"), block(quelle_sha256="0" * 64)):  # App-Angaben in anderen Arten
            with self.assertRaises(vl.AuftragFehler):
                vl.auftrag_lesen(andere)


def app_block(**w):
    werte = {"art": "app-bauen", "kennung": "app123def0", "ref": "main", "commit": COMMIT, "bauabbild_lauf": "88",
             "bauabbild_artefakt": "5151", "bauabbild_manifest": "0" * 64, "app": "probe-app", "app_commit": APP_COMMIT,
             "quelle_release": "app-quelle-probe-app-0123456789", "quelle_sha256": "0" * 64, "zeitlimit": "60"}
    werte.update(w)
    werte = {k: v for k, v in werte.items() if v is not None}
    return "App-Bau\n\n```vm-laeufer\n" + "".join(f"{k} = {v}\n" for k, v in werte.items()) + "```\n"


def bau_block(**w):
    werte = {"art": "bauen", "kennung": "bau123def0", "ref": "bau-vm", "commit": COMMIT, "bauabbild_lauf": "88",
             "bauabbild_artefakt": "5151", "bauabbild_manifest": "0" * 64, "ziel": "minipc", "zeitlimit": "300", "neu": "ja"}
    werte.update(w)
    werte = {k: v for k, v in werte.items() if v is not None}
    return "Bau\n\n```vm-laeufer\n" + "".join(f"{k} = {v}\n" for k, v in werte.items()) + "```\n"


def github_tarball(commit, dateien, oben="lang", pax=True, links=()):
    """tar.gz wie von GitHub (api.github.com/repos/<o>/<r>/tarball/<sha>, geprüft an echten
    Archiven): globaler pax-Kopf „comment“ mit der vollen Commit-ID (git archive), oberster Ordner
    <owner>-<repo>-<sha> mit voller (heute üblich) oder kurzer SHA, zuerst der Ordner selbst."""
    ordner = "o-code-" + (commit if oben == "lang" else commit[:7] if oben == "kurz" else oben)
    puffer = io.BytesIO()
    kopf = {"comment": commit} if pax is True else ({"comment": pax} if pax else {})
    with tarfile.open(fileobj=puffer, mode="w:gz", format=tarfile.PAX_FORMAT, pax_headers=kopf) as t:
        info = tarfile.TarInfo(ordner)
        info.type = tarfile.DIRTYPE
        info.mode = 0o775
        t.addfile(info)
        gesehen = set()
        for name, inhalt in dateien:
            teile = name.split("/")
            for i in range(1, len(teile)):
                d = "/".join(teile[:i])
                if d not in gesehen:
                    gesehen.add(d)
                    di = tarfile.TarInfo(f"{ordner}/{d}")
                    di.type = tarfile.DIRTYPE
                    di.mode = 0o775
                    t.addfile(di)
            fi = tarfile.TarInfo(f"{ordner}/{name}")
            fi.size = len(inhalt)
            fi.mode = 0o664
            t.addfile(fi, io.BytesIO(inhalt))
        for name, ziel in links:
            li = tarfile.TarInfo(f"{ordner}/{name}")
            li.type = tarfile.SYMTYPE
            li.linkname = ziel
            t.addfile(li)
    return puffer.getvalue()


def abbild_anlegen(ordner, extra=None):
    dateien = {"bzImage": b"kernel", "stick/osproto/system.sqfs": b"system" * 100, "stick/EFI/BOOT/BOOTX64.EFI": b"kernel",
               "programme/app": b"app", "commit.txt": (COMMIT + "\n").encode()}
    for name, inhalt in dateien.items():
        p = os.path.join(ordner, name)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "wb") as f:
            f.write(inhalt)
    zeilen = "".join(f"{hashlib.sha256(v).hexdigest()}  {k}\n" for k, v in sorted(dateien.items()))
    with open(os.path.join(ordner, "abbild.sha256"), "w") as f:
        f.write(zeilen)
    if extra:
        with open(os.path.join(ordner, extra), "wb") as f:
            f.write(b"fremd")
    return hashlib.sha256(zeilen.encode()).hexdigest()


class Rechner(unittest.TestCase):
    def test_ziel(self):
        self.assertEqual(vl.auftrag_lesen(block(rechner="eins"))["rechner"], "eins")
        self.assertEqual(vl.ziel_lesen(block(rechner="eins")), "eins")
        self.assertEqual(vl.ziel_lesen(block()), "")
        self.assertEqual(vl.ziel_lesen(block(rechner="beliebig")), "")
        # Ziel auch bei sonst ungültigem Auftrag (dann meldet ihn nur der richtige Rechner)
        self.assertEqual(vl.ziel_lesen(block(rechner="eins", commit="kaputt")), "eins")
        with self.assertRaises(vl.AuftragFehler):
            vl.auftrag_lesen(block(rechner="Eins Zwei"))

    def test_ansprueche(self):
        k = [{"id": 9, "user": {"login": "b"}, "body": "<!-- vm-laeufer:angenommen laeufer=00112233aabbccdd rechner=eins -->\nx"},
             {"id": 5, "user": {"login": "b"}, "body": "<!-- vm-laeufer:angenommen -->\nälterer Stand"},
             {"id": 3, "user": {"login": "fremd"}, "body": "<!-- vm-laeufer:angenommen laeufer=ffffffffffffffff rechner=x -->"},
             {"id": 7, "user": {"login": "b"}, "body": "<!-- vm-laeufer:fertig kennung=x rc=0 -->"}]
        self.assertEqual(vl.ansprueche(k, "b"), [(5, "", ""), (9, "00112233aabbccdd", "eins")])


class Abbild(unittest.TestCase):
    def test_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            m = abbild_anlegen(d)
            vl.manifest_pruefen(d, m)
            with self.assertRaises(vl.AuftragFehler):
                vl.manifest_pruefen(d, "1" * 64)
            with open(os.path.join(d, "bzImage"), "ab") as f:
                f.write(b"x")
            with self.assertRaises(vl.AuftragFehler):
                vl.manifest_pruefen(d, m)
        with tempfile.TemporaryDirectory() as d:
            m = abbild_anlegen(d, extra="boese.sh")
            with self.assertRaises(vl.AuftragFehler):
                vl.manifest_pruefen(d, m)

    def test_archiv_ohne_links(self):
        with tempfile.TemporaryDirectory() as d:
            arch = os.path.join(d, "a.tar.gz")
            with open(arch, "wb") as f:
                f.write(github_tarball(COMMIT, [("werkzeug/x.py", b"print(1)")],
                                       links=[("geheim", "/daten/system/laeufer/vm-laeufer/token-lesen")]))
            ziel = os.path.join(d, "r")
            vl.archiv_entpacken(arch, ziel, COMMIT)
            self.assertTrue(os.path.isfile(os.path.join(ziel, "werkzeug", "x.py")))
            self.assertFalse(os.path.lexists(os.path.join(ziel, "geheim")))
            with self.assertRaises(vl.AuftragFehler):
                vl.archiv_entpacken(arch, os.path.join(d, "r2"), "f" * 40)

    def test_archiv_commit(self):
        """Wie echte GitHub-Archive: Ordner mit voller oder kurzer SHA, Commit im pax-Kopf"""
        anderer = "f" * 40
        faelle = [
            ("volle SHA, pax", dict(oben="lang"), True),
            ("kurze SHA, pax", dict(oben="kurz"), True),
            ("volle SHA, ohne pax", dict(oben="lang", pax=False), True),
            ("kurze SHA, ohne pax", dict(oben="kurz", pax=False), True),
            ("12 Zeichen, ohne pax", dict(oben=COMMIT[:12], pax=False), True),
            ("pax mit anderem Commit", dict(oben="lang", pax=anderer), False),
            ("fremder Ordner, ohne pax", dict(oben="fffffff", pax=False), False),
            ("zu kurz, ohne pax", dict(oben="0123", pax=False), False),
        ]
        for name, art, ok in faelle:
            with self.subTest(name), tempfile.TemporaryDirectory() as d:
                arch = os.path.join(d, "a.tar.gz")
                with open(arch, "wb") as f:
                    f.write(github_tarball(COMMIT, [("werkzeug/laeufer/lauf.py", b"# --raum")], **art))
                if ok:
                    vl.archiv_entpacken(arch, os.path.join(d, "r"), COMMIT)
                    self.assertTrue(os.path.isfile(os.path.join(d, "r", "werkzeug", "laeufer", "lauf.py")))
                else:
                    with self.assertRaises(vl.AuftragFehler) as f:
                        vl.archiv_entpacken(arch, os.path.join(d, "r"), COMMIT)
                    self.assertIn("passt nicht zum Commit", str(f.exception))


class Kvm(unittest.TestCase):
    def test_fehlt_bios(self):
        alt = vl.cpu_flags
        try:
            vl.cpu_flags = lambda: {"fpu", "sse2", "aes"}
            ok, grund = vl.kvm_pruefen("/gibt/es/nicht/kvm")
            self.assertFalse(ok)
            self.assertIn("BIOS", grund)
            self.assertIn("VT-x", grund)
            vl.cpu_flags = lambda: {"fpu", "vmx"}
            ok, grund = vl.kvm_pruefen("/gibt/es/nicht/kvm")
            self.assertFalse(ok)
            self.assertIn("/dev/kvm fehlt", grund)
        finally:
            vl.cpu_flags = alt

    def test_kein_kvm_geraet(self):
        with tempfile.NamedTemporaryFile() as f:
            ok, grund = vl.kvm_pruefen(f.name)
            self.assertFalse(ok)
            self.assertIn("antwortet nicht", grund)

    def test_recht_fehlt(self):
        alt = os.getgroups
        try:
            os.getgroups = lambda: [999999]
            with tempfile.TemporaryDirectory() as d:
                ok, grund = vl.kvm_pruefen(d)  # Ordner: open(O_RDWR) scheitert wie ohne Recht
            self.assertFalse(ok)
            self.assertIn("Virtuelle Maschinen", grund)
        finally:
            os.getgroups = alt


@unittest.skipUnless(einsperren.abi() >= 1, "Landlock fehlt im Kernel")
class Einsperren(unittest.TestCase):
    def test_kein_zugriff_auf_tokens(self):
        with tempfile.TemporaryDirectory() as d:
            geheim = os.path.join(d, "tokens")
            arbeit = os.path.join(d, "arbeit")
            os.makedirs(geheim)
            os.makedirs(arbeit)
            with open(os.path.join(geheim, "token-lesen"), "w") as f:
                f.write("github_pat_geheim")
            probe = ("import os,sys\n"
                     f"try:\n open({os.path.join(geheim, 'token-lesen')!r}).read(); print('TOKEN_GELESEN')\n"
                     "except OSError: print('TOKEN_ZU')\n"
                     f"open({os.path.join(arbeit, 'x')!r},'w').write('1'); print('ARBEIT_OK')\n"
                     "try:\n os.kill(int(sys.argv[1]), 0); print('SIGNAL_RAUS')\n"
                     "except PermissionError: print('SIGNAL_ZU')\n"
                     "try:\n open('/proc/%s/environ' % sys.argv[1],'rb').read(); print('ENVIRON_GELESEN')\n"
                     "except OSError: print('ENVIRON_ZU')\n")
            befehl = [sys.executable, os.path.join(APP, "einsperren.py")]
            for p in ("/usr", "/lib", "/lib64", "/bin", "/etc", "/proc", os.path.dirname(sys.executable)):
                befehl += ["--lesen", p]
            befehl += ["--schreiben", arbeit, "--geraet", "/dev/null", "--", sys.executable, "-I", "-c", probe, str(os.getpid())]
            r = subprocess.run(befehl, capture_output=True, text=True, timeout=60)
            aus = r.stdout + r.stderr
            self.assertIn("TOKEN_ZU", aus)
            self.assertIn("ARBEIT_OK", aus)
            if os.getuid() != 0:
                # root (CAP_SYS_PTRACE) darf trotz Landlock environ lesen; die App ist nie root
                self.assertIn("ENVIRON_ZU", aus)
            if einsperren.abi() >= 6:
                self.assertIn("SIGNAL_ZU", aus)


# ---------------------------------------------------------------------------
# Ganzer Auftrag gegen eine nachgebildete GitHub-API
# ---------------------------------------------------------------------------

LAUF_PY = r'''
import argparse, json, os, sys
a = argparse.ArgumentParser()
for x in ("--raum", "--wurzel", "--ergebnis", "--ref", "--commit", "--tests", "--parallel", "--kerne", "--ram", "--zeitlimit", "--kvm"):
    a.add_argument(x)
a.add_argument("--ohne-ssd", action="store_true")
g = a.parse_args()
erg = g.ergebnis
# eingesperrt: Tokens nicht lesbar, Abbild über bau/ lesbar
try:
    open("TOKENS_PFAD/token-lesen").read(); tok = "TOKEN_GELESEN"
except OSError:
    tok = "TOKEN_ZU"
kernel = open(os.path.join(g.wurzel, "bau", "minipc", "bzImage"), "rb").read().decode()
# eigenes QEMU (im Paket): vorn im PATH, lesbar und ausführbar trotz Landlock
import shutil, subprocess
q = shutil.which("qemu-system-x86_64") or "-"
try:
    qv = subprocess.run([q, "--version"], capture_output=True, text=True).stdout.strip()
except OSError:
    qv = "nicht ausführbar"
open(os.path.join(erg, "zusammenfassung.txt"), "w").write(
    f"ok    {g.tests} raum={g.raum} {tok} kernel={kernel} parallel={g.parallel} qemu={q} qemu_v={qv} "
    f"ovmf={os.environ.get('SAALBURG_OVMF_CODE', '-')}\n")
json.dump({"tests": [{"status": "ok"}]}, open(os.path.join(erg, "ergebnis.json"), "w"))
os.makedirs(os.path.join(erg, "01-test_a"))
open(os.path.join(erg, "01-test_a", "bild.png"), "wb").write(b"\x89PNG-test")
# Fräsen-Sperre: ein „Test“ (eigene Sitzung wie QEMU) zählt, bis die Datei „ende“ da ist
z = dict(l.split("=", 1) for l in open(os.environ["SAALBURG_LAEUFER_ZUSTAND"]).read().splitlines() if "=" in l)
if z.get("testpause") == "ja":
    ordner = os.path.dirname(g.wurzel)
    kind = subprocess.Popen([sys.executable, "-c",
        "import os,sys,time\nn=0\nwhile not os.path.exists(sys.argv[1]+'/ende'):\n n+=1\n"
        " open(sys.argv[1]+'/zaehler','w').write(str(n))\n time.sleep(0.1)\n", ordner], start_new_session=True)
    kind.wait()
    pausen = open(os.environ["SAALBURG_LAEUFER_PAUSEN"]).read().split() if os.path.exists(os.environ["SAALBURG_LAEUFER_PAUSEN"]) else []
    open(os.path.join(erg, "zusammenfassung.txt"), "a").write("pausen=" + ",".join(pausen) + "\n")
'''


# Attrappe von werkzeug/bauvm/bauvm.py: prüft, was die App ihr gibt, und legt ein Abbild an
BAUVM_PY = r'''
import argparse, hashlib, os, sys, tarfile
a = argparse.ArgumentParser()
for x in ("--bauabbild", "--quelle-tar", "--arbeit", "--cache", "--aus", "--bericht", "--ziel", "--kerne", "--ram",
          "--zeitlimit", "--commit", "--ref", "--kvm", "--app", "--sysroot"):
    a.add_argument(x)
a.add_argument("--neu", action="store_true")
g = a.parse_args()
if g.ziel == "app":
    # App-Bau: Sysroot und Quelltext lesbar, Tokens nicht; Ausgabe = App-Ordner, Manifest im Bericht
    try:
        open("TOKENS_PFAD/token-auftraege").read(); tok = "TOKEN_GELESEN"
    except OSError:
        tok = "TOKEN_ZU"
    sr = open(g.sysroot, "rb").read().decode()
    with tarfile.open(g.quelle_tar) as t:
        namen = [m.name.split("/", 1)[-1] for m in t.getmembers() if m.isfile()]
    open(os.path.join(g.cache, "probe"), "w").write("cache")
    os.makedirs(g.bericht, exist_ok=True)
    dateien = {"app.conf": f"kennung = {g.app}\nversion = 1.2\n".encode(), "probe": b"\x7fELF", "LIZENZEN/x.txt": b"MIT"}
    os.makedirs(g.aus, exist_ok=True)
    if "link" in namen:
        os.symlink("/etc/passwd", os.path.join(g.aus, "boese"))
    for n, v in dateien.items():
        os.makedirs(os.path.dirname(os.path.join(g.aus, n)) or g.aus, exist_ok=True)
        open(os.path.join(g.aus, n), "wb").write(v)
    open(os.path.join(g.bericht, "app.sha256"), "w").write(
        "".join(f"{hashlib.sha256(v).hexdigest()}  {n}\n" for n, v in sorted(dateien.items())))
    open(os.path.join(g.bericht, "zusammenfassung.txt"), "w").write(
        f"bau: ok {tok} sysroot={sr} app={g.app} commit={g.commit} quelle={sorted(namen)} cache={g.cache}\n")
    sys.exit(0)
try:
    open("TOKENS_PFAD/token-auftraege").read(); tok = "TOKEN_GELESEN"
except OSError:
    tok = "TOKEN_ZU"
z = dict(l.split("=", 1) for l in open(os.environ["SAALBURG_LAEUFER_ZUSTAND"]).read().splitlines() if "=" in l)
with tarfile.open(g.quelle_tar) as t:
    links = [m.linkname for m in t.getmembers() if m.issym()]
rootfs = open(os.path.join(g.bauabbild, "rootfs.sqfs"), "rb").read().decode()
open(os.path.join(g.cache, "probe"), "w").write("cache")
os.makedirs(g.bericht, exist_ok=True)
info = f"{tok} links={links} rootfs={rootfs} kerne={g.kerne} ram={g.ram} neu={g.neu} zeitlimit={g.zeitlimit}"
if z.get("testwarte") == "ja":
    # wie bauvm.py: liest den Zustand während des Baus, bricht bei der Fräsen-Sperre ab
    import time
    for _ in range(300):
        z = dict(l.split("=", 1) for l in open(os.environ["SAALBURG_LAEUFER_ZUSTAND"]).read().splitlines() if "=" in l)
        if z.get("sperre") == "ja":
            break
        time.sleep(0.1)
if z.get("sperre") == "ja":
    open(os.path.join(g.bericht, "zusammenfassung.txt"), "w").write("abgebrochen: Fräse " + info + "\n")
    sys.exit(10)
dateien = {"bzImage": b"kernel", "kernel.config": b"CONFIG_X=y", "stick/EFI/BOOT/BOOTX64.EFI": b"kernel",
           "stick/osproto/system.sqfs": b"system" * 50, "programme/app": b"app", "version.txt": b"Version: 1",
           "commit.txt": (g.commit + "\n").encode()}
for n, v in dateien.items():
    os.makedirs(os.path.dirname(os.path.join(g.aus, n)) or g.aus, exist_ok=True)
    open(os.path.join(g.aus, n), "wb").write(v)
open(os.path.join(g.aus, "abbild.sha256"), "w").write(
    "".join(f"{hashlib.sha256(v).hexdigest()}  {n}\n" for n, v in sorted(dateien.items())))
open(os.path.join(g.bericht, "zusammenfassung.txt"), "w").write("bau: ok " + info + "\n")
open(os.path.join(g.bericht, "bau.log"), "w").write("==> Fertig\n")
'''


SPERRE = threading.Lock()


class Github(http.server.BaseHTTPRequestHandler):
    zustand = None

    def log_message(self, *_):
        pass

    def antwort(self, code, daten=None, roh=None, kopf=None):
        body = roh if roh is not None else json.dumps(daten if daten is not None else {}).encode()
        self.send_response(code)
        for k, v in (kopf or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def lesen(self):
        n = int(self.headers.get("Content-Length") or 0)
        return json.loads(self.rfile.read(n) or b"{}")

    def do_GET(self):
        z = self.zustand
        auth = self.headers.get("Authorization")
        z["anfragen"].append(("GET", self.path, auth))
        p = self.path
        if p.startswith("/speicher/"):
            # Umleitungsziel: darf nie einen Token sehen
            if auth:
                z["token_am_speicher"] = True
            return self.antwort(200, roh=z["dateien"][p])
        if p == "/user":
            return self.antwort(200, {"login": "besitzer"})
        if p.startswith("/repos/o/test/issues?"):
            # Störung nachstellen: Liste antwortet mit Fehler oder zeigt einzelne Issues nicht
            if z.get("liste_code"):
                return self.antwort(z["liste_code"], {"message": "Service Unavailable"})
            sichtbar = [i for i in z["issues"] if i["number"] not in z.get("versteckt", ())]
            if "state=all" in p:
                return self.antwort(200, sorted(sichtbar, key=lambda i: -i["number"])[:1])
            return self.antwort(200, [i for i in sichtbar if i["state"] == "open"])
        m = re.fullmatch(r"/repos/o/test/issues/(\d+)", p)
        if m:
            z.setdefault("einzeln", []).append(int(m.group(1)))
            for i in z["issues"]:
                if i["number"] == int(m.group(1)):
                    return self.antwort(200, dict({"labels": [{"name": "vm-laeufer"}]}, **i))
            return self.antwort(404, {"message": "Not Found"})
        if p.startswith("/repos/o/test/issues/") and "/comments" in p:
            nr = int(p.split("/")[5])
            with SPERRE:
                liste = list(z["kommentare"].get(nr, []))
            return self.antwort(200, liste)
        if p.startswith("/repos/o/code/tarball/"):
            if auth != "Bearer " + "L" * 30:
                return self.antwort(401, {})
            return self.antwort(302, roh=b"", kopf={"Location": f"http://127.0.0.1:{z['port']}/speicher/code.tar.gz"})
        if p.startswith("/repos/o/code/actions/artifacts/5151/zip"):
            if auth != "Bearer " + "L" * 30:
                return self.antwort(401, {})
            return self.antwort(302, roh=b"", kopf={"Location": f"http://127.0.0.1:{z['port']}/speicher/bauabbild.zip"})
        if p.startswith("/repos/o/code/actions/artifacts/4242/zip"):
            if auth != "Bearer " + "L" * 30:
                return self.antwort(401, {})
            return self.antwort(302, roh=b"", kopf={"Location": f"http://127.0.0.1:{z['port']}/speicher/abbild.zip"})
        if p.startswith("/repos/o/code/releases/tags/bauabbild-"):
            if auth != "Bearer " + "L" * 30:
                return self.antwort(401, {})
            tag = p.rsplit("/", 1)[1]
            if tag not in z.get("bau_releases", {}):
                return self.antwort(404, {"message": "Not Found"})
            return self.antwort(200, {"tag_name": tag, "assets": [
                {"id": 61, "name": "bauabbild.sha256", "size": 10},
                {"id": 66, "name": "bauabbild.tar", "size": len(z["bau_releases"][tag])}]})
        if p.startswith("/repos/o/code/releases/tags/abbild-"):
            if auth != "Bearer " + "L" * 30:
                return self.antwort(401, {})
            tag = p.rsplit("/", 1)[1]
            if tag not in z.get("abbild_releases", {}):
                return self.antwort(404, {"message": "Not Found"})
            return self.antwort(200, {"tag_name": tag, "assets": [
                {"id": 71, "name": "abbild.sha256", "size": 10},
                {"id": 72, "name": "abbild.tar", "size": len(z["abbild_releases"][tag])}]})
        if p == "/repos/o/code/releases/assets/72":
            if auth != "Bearer " + "L" * 30 or self.headers.get("Accept") != "application/octet-stream":
                return self.antwort(401, {})
            return self.antwort(302, roh=b"", kopf={"Location": f"http://127.0.0.1:{z['port']}/speicher/abbild.tar"})
        if p == "/repos/o/code/releases/assets/66":
            if auth != "Bearer " + "L" * 30 or self.headers.get("Accept") != "application/octet-stream":
                return self.antwort(401, {})
            return self.antwort(302, roh=b"", kopf={"Location": f"http://127.0.0.1:{z['port']}/speicher/bauabbild.tar"})
        if p.startswith("/repos/o/test/releases/tags/app-quelle-"):
            if auth != "Bearer " + "A" * 30:
                return self.antwort(401, {})
            tag = p.rsplit("/", 1)[1]
            if tag not in z.get("quellen", {}):
                return self.antwort(404, {"message": "Not Found"})
            return self.antwort(200, {"tag_name": tag, "assets": [{"id": 77, "name": "quelle.tar.gz",
                                                                   "size": len(z["quellen"][tag])}]})
        if p == "/repos/o/test/releases/assets/77":
            if auth != "Bearer " + "A" * 30 or self.headers.get("Accept") != "application/octet-stream":
                return self.antwort(401, {})
            return self.antwort(302, roh=b"", kopf={"Location": f"http://127.0.0.1:{z['port']}/speicher/quelle.tar.gz"})
        if p.startswith("/repos/o/test/git/ref/heads/"):
            return self.antwort(404, {"message": "Not Found"})
        return self.antwort(404, {"message": "?"})

    def do_POST(self):
        z = self.zustand
        if self.path.startswith("/uploads/"):
            n = int(self.headers.get("Content-Length") or 0)
            daten = self.rfile.read(n)
            z["anfragen"].append(("POST", self.path, self.headers.get("Authorization")))
            z.setdefault("anhaenge", {})[self.path.split("name=", 1)[1]] = daten
            return self.antwort(201, {"id": len(z["anhaenge"])})
        d = self.lesen()
        z["anfragen"].append(("POST", self.path, self.headers.get("Authorization")))
        p = self.path
        if p.startswith("/repos/o/test/issues/") and p.endswith("/comments"):
            nr = int(p.split("/")[5])
            if z.get("schranke") and vl.MARKE_AN in d["body"]:
                # Wettlauf erzwingen: beide Ansprüche zugleich schreiben
                try:
                    z["schranke"].wait(10)
                except threading.BrokenBarrierError:
                    pass
            with SPERRE:
                z["naechste_id"] = z.get("naechste_id", 100) + 1
                k = {"id": z["naechste_id"], "user": {"login": "besitzer"}, "body": d["body"]}
                z["kommentare"].setdefault(nr, []).append(k)
            return self.antwort(201, k)
        if p == "/repos/o/test/git/blobs":
            z["blobs"].append(base64.b64decode(d["content"]))
            return self.antwort(201, {"sha": f"blob{len(z['blobs'])}"})
        if p == "/repos/o/test/git/trees":
            z["baum"] = d
            return self.antwort(201, {"sha": "baum1"})
        if p == "/repos/o/test/git/commits":
            return self.antwort(201, {"sha": "commit1"})
        if p == "/repos/o/test/git/refs":
            z["ref"] = d
            return self.antwort(201, {})
        if p == "/repos/o/test/releases":
            z["release"] = d
            return self.antwort(201, {"id": 31, "upload_url": f"http://127.0.0.1:{z['port']}/uploads/repos/o/test/releases/31/assets{{?name,label}}"})
        return self.antwort(404, {})

    def do_DELETE(self):
        z = self.zustand
        z["anfragen"].append(("DELETE", self.path, self.headers.get("Authorization")))
        if self.path.startswith("/repos/o/test/issues/comments/"):
            kid = int(self.path.rsplit("/", 1)[1])
            with SPERRE:
                z.setdefault("geloescht", []).append(kid)
                for liste in z["kommentare"].values():
                    liste[:] = [k for k in liste if k.get("id") != kid]
            return self.antwort(204, roh=b"")
        return self.antwort(404, {})

    def do_PATCH(self):
        z = self.zustand
        d = self.lesen()
        p = self.path
        if p.startswith("/repos/o/test/issues/"):
            nr = int(p.split("/")[5])
            for i in z["issues"]:
                if i["number"] == nr:
                    i["state"] = d.get("state", i["state"])
            return self.antwort(200, {})
        return self.antwort(404, {})


class GanzerAuftrag(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.tokens = os.path.join(self.d, "tokens")
        lauf_py = LAUF_PY.replace("TOKENS_PFAD", self.tokens)
        # Archiv des Codes (Aufbau wie bei GitHub: volle SHA im Ordner, Commit im pax-Kopf)
        # mit Attrappe von lauf.py
        code = github_tarball(COMMIT, [("werkzeug/laeufer/lauf.py", lauf_py.encode()), ("werkzeug/test_a.py", b""),
                                       ("werkzeug/bauvm/bauvm.py", BAUVM_PY.replace("TOKENS_PFAD", self.tokens).encode())],
                              links=[("system/saalburg.css", "/usr/lib/osproto/aussehen/saalburg.css")])
        bauabbild = {"bzImage": b"bauvm-kernel", "rootfs.sqfs": b"wurzel", "version.txt": b"eingaben=x\n"}
        bz = io.BytesIO()
        zeilen = "".join(f"{hashlib.sha256(v).hexdigest()}  {k}\n" for k, v in sorted(bauabbild.items()))
        with zipfile.ZipFile(bz, "w") as zf:
            for k, v in bauabbild.items():
                zf.writestr(k, v)
            zf.writestr("bauabbild.sha256", zeilen)
        self.bau_manifest = hashlib.sha256(zeilen.encode()).hexdigest()
        self.bau_zip = bz.getvalue()
        # dasselbe Bau-Abbild als bauabbild.tar eines Releases (ab 1.11)
        bt = io.BytesIO()
        with tarfile.open(fileobj=bt, mode="w") as t:
            for k, v in sorted(list(bauabbild.items()) + [("bauabbild.sha256", zeilen.encode())]):
                info = tarfile.TarInfo(k)
                info.size = len(v)
                t.addfile(info, io.BytesIO(v))
        self.bau_tar = bt.getvalue()
        # Bau-Abbild mit Sysroot-Zusatz (App-Bau)
        bauabbild["sysroot.sqfs"] = b"sysroot-probe"
        bz = io.BytesIO()
        zeilen = "".join(f"{hashlib.sha256(v).hexdigest()}  {k}\n" for k, v in sorted(bauabbild.items()))
        with zipfile.ZipFile(bz, "w") as zf:
            for k, v in bauabbild.items():
                zf.writestr(k, v)
            zf.writestr("bauabbild.sha256", zeilen)
        self.sr_manifest = hashlib.sha256(zeilen.encode()).hexdigest()
        self.sr_zip = bz.getvalue()
        self.quelle = github_tarball(APP_COMMIT, [("bauen.sh", b"#!/bin/sh\n"), ("app.conf", b"kennung = probe-app\n")])
        abbild = os.path.join(self.d, "abbild-quelle")
        os.makedirs(abbild)
        self.manifest = abbild_anlegen(abbild)
        zpuffer = io.BytesIO()
        with zipfile.ZipFile(zpuffer, "w") as zf:
            for wurzel, _, namen in os.walk(abbild):
                for n in namen:
                    p = os.path.join(wurzel, n)
                    zf.write(p, os.path.relpath(p, abbild))
        self.zip = zpuffer.getvalue()
        # dasselbe Abbild als abbild.tar eines Releases (ab 1.12; wie der Ablage-Job: Ordner und Dateien)
        tpuffer = io.BytesIO()
        with tarfile.open(fileobj=tpuffer, mode="w") as t:
            for wurzel, ordner, namen in sorted(os.walk(abbild)):
                for n in sorted(ordner) + sorted(namen):
                    p = os.path.join(wurzel, n)
                    t.add(p, arcname=os.path.relpath(p, abbild), recursive=False)
        self.abbild_tar = tpuffer.getvalue()
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Github)
        port = self.srv.server_address[1]
        Github.zustand = {"port": port, "anfragen": [], "kommentare": {}, "blobs": [], "token_am_speicher": False,
                          "dateien": {"/speicher/code.tar.gz": code, "/speicher/abbild.zip": self.zip,
                                      "/speicher/bauabbild.zip": self.bau_zip, "/speicher/quelle.tar.gz": self.quelle,
                                      "/speicher/bauabbild.tar": self.bau_tar, "/speicher/abbild.tar": self.abbild_tar},
                          "issues": []}
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.home = os.path.join(self.d, "home")
        os.makedirs(self.home)
        # QEMU im Paket (Attrappe wie qemu/ des Läufers): bin/qemu-system-x86_64, share/qemu/ mit Firmware
        self.qemu = os.path.join(self.d, "paket-qemu")
        os.makedirs(os.path.join(self.qemu, "bin"))
        os.makedirs(os.path.join(self.qemu, "share", "qemu"))
        with open(os.path.join(self.qemu, "bin", "qemu-system-x86_64"), "w") as f:
            f.write("#!/bin/sh\necho QEMU-EIGEN\n")
        os.chmod(os.path.join(self.qemu, "bin", "qemu-system-x86_64"), 0o755)
        for n in ("edk2-x86_64-code.fd", "edk2-i386-vars.fd"):
            open(os.path.join(self.qemu, "share", "qemu", n), "w").close()
        os.makedirs(self.tokens)
        for n, w in (("lesen", "L" * 30), ("auftraege", "A" * 30)):
            with open(os.path.join(self.tokens, f"token-{n}"), "w") as f:
                f.write(w)
        # wie auf Saalburg: Zustand in einem eigenen Ordner (/run/laeufer/<k>), getrennt von den Tokens
        os.makedirs(os.path.join(self.d, "run"))
        self.zustand_datei = os.path.join(self.d, "run", "zustand")
        with open(self.zustand_datei, "w") as f:
            f.write("freigabe=ja\npause=nein\nvms=2\nkerne=2\nram_mb=3072\n")

    def tearDown(self):
        self.srv.shutdown()
        self.srv.server_close()
        subprocess.run(["chmod", "-R", "u+w", self.d])
        subprocess.run(["rm", "-rf", self.d])

    def laeufer(self, sekunden=60, kvm="tcg", home=None, qemu=True):
        # kvm="tcg": ohne KVM in TCG erlaubt (Testrechner haben oft kein /dev/kvm);
        # kvm="fehlt": /dev/kvm gibt es nicht, TCG nicht erlaubt (wie ein Rechner mit VT-x aus)
        extra = {"VM_LAEUFER_TCG": "ja"} if kvm == "tcg" else {"VM_LAEUFER_KVM_GERAET": "/gibt/es/nicht/kvm"}
        home = home or self.home
        env = dict(os.environ, HOME=home, XDG_RUNTIME_DIR=home, USER="vm-laeufer", **extra, VM_LAEUFER_ANSPRUCH_S="0.5",
                   VM_LAEUFER_ZUSTAND=self.zustand_datei, VM_LAEUFER_TOKENS=self.tokens, VL_TOKENS=self.tokens,
                   VM_LAEUFER_API=f"http://127.0.0.1:{Github.zustand['port']}",
                   VM_LAEUFER_UPLOADS=f"http://127.0.0.1:{Github.zustand['port']}/uploads",
                   VM_LAEUFER_CODE_REPO="o/code", VM_LAEUFER_AUFTRAG_REPO="o/test")
        # QEMU im Paket: Attrappe bzw. ein Ordner ohne QEMU (Paket beschädigt)
        env["VM_LAEUFER_QEMU"] = self.qemu if qemu else os.path.join(self.d, "gibt-es-nicht")
        env.pop("SAALBURG_WERKZEUG_QEMU", None)
        p = subprocess.Popen([sys.executable, "-I", os.path.join(APP, "vm_laeufer.py")], env=env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        return p

    def warte(self, bedingung, sekunden=60):
        import time
        ende = time.time() + sekunden
        while time.time() < ende:
            if bedingung():
                return True
            time.sleep(0.5)
        return False

    @unittest.skipUnless(einsperren.abi() >= 1, "Landlock fehlt im Kernel")
    def auftrag_einzeln(self, liste_code=None):
        """Issue-Liste zeigt den Auftrag nicht (bzw. antwortet mit Fehler): einzeln gefunden"""
        z = Github.zustand
        body = block(abbild_manifest=self.manifest, abbild_zip_sha256=hashlib.sha256(self.zip).hexdigest(), katalog="nein")
        z["issues"] = [
            {"number": 6, "title": "alt", "state": "closed", "user": {"login": "besitzer"}, "body": body},
            {"number": 7, "title": "VM-Läufer", "state": "open", "user": {"login": "besitzer"}, "body": body},
            {"number": 8, "title": "anderes Label", "state": "open", "user": {"login": "besitzer"}, "body": body,
             "labels": [{"name": "testplatz"}]},
            {"number": 10, "title": "nach der Lücke", "state": "open", "user": {"login": "besitzer"}, "body": body},
        ]
        z["versteckt"] = {7, 8, 10}
        if liste_code:
            # Liste von Anfang an gestört: Ausgangspunkt aus einem früheren Lauf
            z["liste_code"] = liste_code
            with open(os.path.join(self.home, "suche.json"), "w") as f:
                json.dump({"hoechste": 6, "geprueft": 1}, f)
        p = self.laeufer()
        try:
            ok = self.warte(lambda: all(i["state"] == "closed" for i in z["issues"] if i["number"] in (7, 10)), 120)
        finally:
            with open(self.zustand_datei, "w") as f:
                f.write("freigabe=nein\n")
            try:
                aus = p.communicate(timeout=30)[0]
            except subprocess.TimeoutExpired:
                p.kill()
                aus = p.communicate()[0]
        self.assertTrue(ok, aus)
        for nr in (7, 10):
            texte = [k["body"] for k in z["kommentare"].get(nr, [])]
            self.assertTrue(any(vl.MARKE_FERTIG in t and "rc=0" in t for t in texte), (nr, texte))
        self.assertNotIn(8, z["kommentare"], "Issue ohne Label vm-laeufer darf nicht bearbeitet werden")
        self.assertLessEqual(max(z["einzeln"]), 12, "Einzelabfrage endet nach zwei fehlenden Nummern")
        with open(os.path.join(self.home, "suche.json")) as f:
            self.assertEqual(json.load(f)["hoechste"], 10)
        return aus

    @unittest.skipUnless(einsperren.abi() >= 1, "Landlock fehlt im Kernel")
    def test_ohne_issue_liste(self):
        aus = self.auftrag_einzeln()
        self.assertIn("nur einzeln gefunden", aus)

    @unittest.skipUnless(einsperren.abi() >= 1, "Landlock fehlt im Kernel")
    def test_issue_liste_503(self):
        aus = self.auftrag_einzeln(503)
        self.assertIn("suche einzeln", aus)

    @unittest.skipUnless(einsperren.abi() >= 1, "Landlock fehlt im Kernel")
    def test_auftrag(self):
        z = Github.zustand
        body = block(abbild_manifest=self.manifest, abbild_zip_sha256=hashlib.sha256(self.zip).hexdigest(), katalog="nein")
        z["issues"] = [
            {"number": 5, "title": "fremd", "state": "open", "user": {"login": "jemand"}, "body": body},
            {"number": 7, "title": "VM-Läufer", "state": "open", "user": {"login": "besitzer"}, "body": body},
        ]
        p = self.laeufer()
        try:
            ok = self.warte(lambda: any(i["number"] == 7 and i["state"] == "closed" for i in z["issues"]), 90)
        finally:
            with open(self.zustand_datei, "w") as f:
                f.write("freigabe=nein\n")
            try:
                aus = p.communicate(timeout=30)[0]
            except subprocess.TimeoutExpired:
                p.kill()
                aus = p.communicate()[0]
        self.assertTrue(ok, aus)
        texte = [k["body"] for k in z["kommentare"].get(7, [])]
        self.assertTrue(any(vl.MARKE_AN in t for t in texte), texte)
        fertig = [t for t in texte if vl.MARKE_FERTIG in t]
        self.assertTrue(fertig and "rc=0" in fertig[0], (texte, [b[:3000] for b in z["blobs"]]))
        self.assertIn("raum=sandbox", fertig[0])
        self.assertIn("TOKEN_ZU", fertig[0])
        self.assertIn("kernel=kernel", fertig[0])
        self.assertIn("parallel=2", fertig[0])
        q = os.path.join(self.qemu, "bin", "qemu-system-x86_64")
        self.assertIn(f"qemu={q} qemu_v=QEMU-EIGEN", fertig[0], "eigenes QEMU vorn im PATH und ausführbar")
        self.assertIn(f"ovmf={os.path.join(self.qemu, 'share', 'qemu', 'edk2-x86_64-code.fd')}", fertig[0])
        self.assertFalse(any("QEMU des Systems" in t for t in texte), texte)
        self.assertNotIn(5, z["kommentare"], "fremdes Issue darf nicht bearbeitet werden")
        self.assertFalse(z["token_am_speicher"], "Token ging an das Umleitungsziel")
        pfade = [e["path"] for e in z["baum"]["tree"]]
        self.assertIn("7-abc123def0/01-test_a/bild.png", pfade)
        self.assertEqual(z["ref"]["ref"], "refs/heads/vm-laeufer-ergebnisse")
        self.assertTrue(os.path.exists(os.path.join(self.home, "abbilder", self.manifest, ".geprueft")))
        for methode, pfad, auth in z["anfragen"]:
            if "/issues" in pfad or "/git/" in pfad or pfad == "/user":
                self.assertEqual(auth, "Bearer " + "A" * 30, pfad)

    @unittest.skipUnless(einsperren.abi() >= 1, "Landlock fehlt im Kernel")
    def test_bauen(self):
        """Bau-Auftrag: Bau-Abbild geprüft, bauvm.py eingesperrt (Tokens zu), Archiv mit Links nur
        lesbar übergeben, Zwischenspeicher bleibt, Abbild geprüft als Release-Anhang, Prüfsummen im
        Kommentar „fertig“, Token nur an API und Upload-Adresse"""
        z = Github.zustand
        with open(self.zustand_datei, "w") as f:
            f.write("freigabe=ja\npause=nein\nvms=2\nkerne=2\nram_mb=3072\nkerne_gesamt=3\n")
        texte = self.auftrag_bis_fertig(21, bau_block(bauabbild_manifest=self.bau_manifest,
                                                      bauabbild_zip_sha256=hashlib.sha256(self.bau_zip).hexdigest()))
        fertig = [t for t in texte if vl.MARKE_FERTIG in t]
        self.assertTrue(fertig and "rc=0" in fertig[0] and "art=bauen release=vm-bau-21-bau123def0" in fertig[0], texte)
        f = fertig[0]
        self.assertIn("TOKEN_ZU", f)
        self.assertIn("links=['/usr/lib/osproto/aussehen/saalburg.css']", f, "Archiv mit Links unverändert in die VM")
        self.assertIn("rootfs=wurzel", f)
        self.assertIn("kerne=3 ram=6656 neu=True zeitlimit=300", f, "ganzer Läufer: N−1 Kerne, RAM aller VMs")
        kopf = dict(t.split("=", 1) for t in f.split("-->")[0].split() if "=" in t)
        self.assertEqual(hashlib.sha256(z["anhaenge"]["abbild.sha256"]).hexdigest(), kopf["manifest"])
        self.assertEqual(hashlib.sha256(z["anhaenge"]["abbild.tar"]).hexdigest(), kopf["tar_sha256"])
        with tarfile.open(fileobj=io.BytesIO(z["anhaenge"]["abbild.tar"])) as t:
            namen = sorted(m.name for m in t.getmembers())
        self.assertIn("stick/osproto/system.sqfs", namen)
        self.assertIn("abbild.sha256", namen)
        self.assertEqual(z["release"]["tag_name"], "vm-bau-21-bau123def0")
        self.assertTrue(os.path.exists(os.path.join(self.home, "bau-cache", "probe")), "Zwischenspeicher bleibt")
        self.assertFalse(os.path.exists(os.path.join(self.home, "arbeit", "auftrag")), "Auftragsordner weggeräumt")
        self.assertFalse(z["token_am_speicher"])
        for methode, pfad, auth in z["anfragen"]:
            if pfad.startswith("/uploads/") or "/issues" in pfad or "/releases" in pfad:
                self.assertEqual(auth, "Bearer " + "A" * 30, pfad)
        pfade = [e["path"] for e in z["baum"]["tree"]]
        self.assertIn("21-bau123def0/bau.log", pfade)

    @unittest.skipUnless(einsperren.abi() >= 1, "Landlock fehlt im Kernel")
    def test_bauen_fraese(self):
        """Fräsen-Sperre während des Baus: rc=fraese, kein Release"""
        z = Github.zustand
        with open(self.zustand_datei, "w") as f:
            f.write("freigabe=ja\npause=nein\nvms=1\nkerne=2\nram_mb=3072\ntestwarte=ja\n")
        z["issues"] = [{"number": 22, "title": "x", "state": "open", "user": {"login": "besitzer"},
                        "body": bau_block(bauabbild_manifest=self.bau_manifest, neu="nein")}]
        p = self.laeufer()
        try:
            # Bau läuft (Statuszeile), dann meldet eine App „nicht unterbrechen“
            st = os.path.join(self.home, "laeufer.status")
            self.assertTrue(self.warte(lambda: "Bau-VM" in vl_lesen(st), 60))
            with open(self.zustand_datei, "w") as f:
                f.write("freigabe=ja\npause=ja\nvms=1\nkerne=2\nram_mb=3072\ntestwarte=ja\nsperre=ja\n")
            ok = self.warte(lambda: z["issues"][0]["state"] == "closed", 60)
        finally:
            with open(self.zustand_datei, "w") as f:
                f.write("freigabe=nein\n")
            aus = p.communicate(timeout=30)[0]
        self.assertTrue(ok, aus)
        texte = [k["body"] for k in z["kommentare"].get(22, [])]
        fertig = [t for t in texte if vl.MARKE_FERTIG in t]
        self.assertTrue(fertig and "rc=fraese" in fertig[0] and "Fräse" in fertig[0], texte)
        self.assertNotIn("release", z)

    def test_fraese_keine_auftraege(self):
        """Fräsen-Sperre vor dem Auftrag: nichts angenommen, keine Abfrage, Statuszeile; danach
        nimmt der Läufer den Auftrag von selbst"""
        import time
        z = Github.zustand
        with open(self.zustand_datei, "w") as f:
            f.write("freigabe=ja\npause=ja\nsperre=ja\nvms=2\nkerne=2\nram_mb=3072\n")
        z["issues"] = [{"number": 31, "title": "x", "state": "open", "user": {"login": "besitzer"},
                        "body": block(abbild_manifest=self.manifest, katalog="nein")}]
        p = self.laeufer()
        try:
            time.sleep(5)
            self.assertEqual(z["anfragen"], [], "während der Fräse keine Abfrage")
            with open(os.path.join(self.home, "laeufer.status")) as f:
                self.assertIn("Fräse läuft – pausiert", f.read())
            with open(self.zustand_datei, "w") as f:
                f.write("freigabe=ja\npause=nein\nvms=2\nkerne=2\nram_mb=3072\n")
            ok = self.warte(lambda: z["issues"][0]["state"] == "closed", 90)
        finally:
            with open(self.zustand_datei, "w") as f:
                f.write("freigabe=nein\n")
            aus = p.communicate(timeout=30)[0]
        self.assertTrue(ok, aus)
        fertig = [k["body"] for k in z["kommentare"].get(31, []) if vl.MARKE_FERTIG in k["body"]]
        self.assertTrue(fertig and "rc=0" in fertig[0], fertig)

    @unittest.skipUnless(einsperren.abi() >= 1, "Landlock fehlt im Kernel")
    def test_fraese_haelt_tests_an(self):
        """Fräsen-Sperre während der Tests: ganzer Lauf angehalten (auch ein Test in eigener Sitzung),
        Statuszeile „Fräse läuft – pausiert“; danach fortgesetzt, Pausen für lauf.py, rc=0"""
        import time
        z = Github.zustand
        grund = "freigabe=ja\npause=nein\nvms=2\nkerne=2\nram_mb=3072\ntestpause=ja\n"
        with open(self.zustand_datei, "w") as f:
            f.write(grund)
        z["issues"] = [{"number": 32, "title": "x", "state": "open", "user": {"login": "besitzer"},
                        "body": block(abbild_manifest=self.manifest, katalog="nein")}]
        ordner = os.path.join(self.home, "arbeit", "auftrag")
        zaehler = os.path.join(ordner, "zaehler")

        def zahl():
            try:
                return int(vl_lesen(zaehler) or 0)
            except ValueError:
                return 0
        p = self.laeufer()
        try:
            self.assertTrue(self.warte(lambda: zahl() > 3, 60), "Test zählt nicht")
            with open(self.zustand_datei, "w") as f:
                f.write(grund.replace("pause=nein", "pause=ja") + "sperre=ja\n")
            st = os.path.join(self.home, "laeufer.status")
            self.assertTrue(self.warte(lambda: "Fräse läuft – pausiert" in vl_lesen(st), 15))
            time.sleep(1.5)
            n1 = zahl()
            time.sleep(3)
            self.assertEqual(zahl(), n1, "Test läuft trotz Fräse weiter")
            with open(st) as f:
                self.assertIn("angehalten", f.read())
            with open(self.zustand_datei, "w") as f:
                f.write(grund)
            self.assertTrue(self.warte(lambda: zahl() > n1 + 3, 20), "nach der Fräse nicht fortgesetzt")
            open(os.path.join(ordner, "ende"), "w").close()
            ok = self.warte(lambda: z["issues"][0]["state"] == "closed", 60)
        finally:
            with open(self.zustand_datei, "w") as f:
                f.write("freigabe=nein\n")
            aus = p.communicate(timeout=30)[0]
        self.assertTrue(ok, aus)
        fertig = [k["body"] for k in z["kommentare"].get(32, []) if vl.MARKE_FERTIG in k["body"]]
        self.assertTrue(fertig and "rc=0" in fertig[0] and "pausen=anzahl=1,sekunden=" in fertig[0], (fertig, aus))
        self.assertIn("Fräse läuft – Auftrag", aus)
        self.assertIn("Fräse fertig", aus)

    @unittest.skipUnless(einsperren.abi() >= 1, "Landlock fehlt im Kernel")
    def test_fraese_freigabe_endet(self):
        """Freigabe endet während der Fräsen-Pause: Lauf fortgesetzt und beendet (kein Rest bleibt
        angehalten), rc=aus"""
        z = Github.zustand
        grund = "freigabe=ja\npause=nein\nvms=2\nkerne=2\nram_mb=3072\ntestpause=ja\n"
        with open(self.zustand_datei, "w") as f:
            f.write(grund)
        z["issues"] = [{"number": 33, "title": "x", "state": "open", "user": {"login": "besitzer"},
                        "body": block(abbild_manifest=self.manifest, katalog="nein")}]
        zaehler = os.path.join(self.home, "arbeit", "auftrag", "zaehler")
        p = self.laeufer()
        try:
            self.assertTrue(self.warte(lambda: os.path.exists(zaehler), 60))
            with open(self.zustand_datei, "w") as f:
                f.write(grund + "sperre=ja\n")
            st = os.path.join(self.home, "laeufer.status")
            self.assertTrue(self.warte(lambda: "angehalten" in vl_lesen(st), 15))
        finally:
            with open(self.zustand_datei, "w") as f:
                f.write("freigabe=nein\n")
            aus = p.communicate(timeout=40)[0]
        self.assertEqual(p.returncode, 0, aus)
        # kein Prozess des Laufs bleibt (angehalten) übrig
        r = subprocess.run(["pgrep", "-f", os.path.join(self.home, "arbeit")], capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "", aus)

    @unittest.skipUnless(einsperren.abi() >= 1, "Landlock fehlt im Kernel")
    def test_auftrag_abbild_aus_release(self):
        """Testauftrag mit Abbild aus dem Release abbild-<lauf> im Code-Repo (ab 1.12): Lese-Token nur an die
        API, Umleitung zum Speicher ohne Token; tar-Prüfsumme und Manifest geprüft; kein Artefakt geladen"""
        z = Github.zustand
        z["abbild_releases"] = {"abbild-77": self.abbild_tar}
        texte = self.auftrag_bis_fertig(28, block(abbild_artefakt=None, abbild_release="abbild-77",
                                                  abbild_tar_sha256=hashlib.sha256(self.abbild_tar).hexdigest(),
                                                  abbild_manifest=self.manifest, katalog="nein"))
        fertig = [t for t in texte if vl.MARKE_FERTIG in t]
        self.assertTrue(fertig and "rc=0" in fertig[0], texte)
        self.assertIn("kernel=kernel", fertig[0])
        pfade = [pfad for _, pfad, _ in z["anfragen"]]
        self.assertIn("/repos/o/code/releases/assets/72", pfade)
        self.assertFalse([pf for pf in pfade if "/actions/artifacts/" in pf], "kein Artefakt geladen")
        self.assertFalse(z["token_am_speicher"], "Token ging an das Umleitungsziel")
        self.assertTrue(os.path.exists(os.path.join(self.home, "abbilder", self.manifest, ".geprueft")))
        for methode, pfad, auth in z["anfragen"]:
            if pfad.startswith("/repos/o/code/"):
                self.assertEqual(auth, "Bearer " + "L" * 30, pfad)

    def test_auftrag_abbild_release_falsch(self):
        """abbild.tar mit anderer Prüfsumme als im Auftrag bzw. mit Link: kein Test, rc=fehler"""
        z = Github.zustand
        z["abbild_releases"] = {"abbild-77": self.abbild_tar}
        texte = self.auftrag_bis_fertig(29, block(abbild_artefakt=None, abbild_release="abbild-77",
                                                  abbild_tar_sha256="1" * 64, abbild_manifest=self.manifest, katalog="nein"))
        fertig = [t for t in texte if vl.MARKE_FERTIG in t]
        self.assertTrue(fertig and "rc=fehler" in fertig[0] and "abbild.tar hat nicht die Prüfsumme" in fertig[0], texte)
        bt = io.BytesIO()
        with tarfile.open(fileobj=bt, mode="w") as t:
            info = tarfile.TarInfo("bzImage")
            info.type = tarfile.SYMTYPE
            info.linkname = "/etc/passwd"
            t.addfile(info)
        daten = bt.getvalue()
        z["abbild_releases"] = {"abbild-77": daten}
        z["dateien"]["/speicher/abbild.tar"] = daten
        z["kommentare"] = {}
        with open(self.zustand_datei, "w") as f:
            f.write("freigabe=ja\npause=nein\nvms=2\nkerne=2\nram_mb=3072\n")
        texte = self.auftrag_bis_fertig(30, block(abbild_artefakt=None, abbild_release="abbild-77",
                                                  abbild_tar_sha256=hashlib.sha256(daten).hexdigest(),
                                                  abbild_manifest=self.manifest, katalog="nein"))
        fertig = [t for t in texte if vl.MARKE_FERTIG in t]
        self.assertTrue(fertig and "rc=fehler" in fertig[0] and "unsicherer Eintrag in abbild.tar" in fertig[0], texte)

    @unittest.skipUnless(einsperren.abi() >= 1, "Landlock fehlt im Kernel")
    def test_bauen_aus_release(self):
        """Bau-Auftrag mit Bau-Abbild aus dem Release bauabbild-<lauf> im Code-Repo (ab 1.11): Lese-Token nur
        an die API, Umleitung zum Speicher ohne Token; tar-Prüfsumme und Manifest geprüft; kein Artefakt geladen"""
        z = Github.zustand
        z["bau_releases"] = {"bauabbild-88": self.bau_tar}
        with open(self.zustand_datei, "w") as f:
            f.write("freigabe=ja\npause=nein\nvms=2\nkerne=2\nram_mb=3072\nkerne_gesamt=3\n")
        texte = self.auftrag_bis_fertig(24, bau_block(bauabbild_artefakt=None, bauabbild_release="bauabbild-88",
                                                      bauabbild_tar_sha256=hashlib.sha256(self.bau_tar).hexdigest(),
                                                      bauabbild_manifest=self.bau_manifest))
        fertig = [t for t in texte if vl.MARKE_FERTIG in t]
        self.assertTrue(fertig and "rc=0" in fertig[0] and "art=bauen release=vm-bau-24-bau123def0" in fertig[0], texte)
        self.assertIn("rootfs=wurzel", fertig[0])
        pfade = [pfad for _, pfad, _ in z["anfragen"]]
        self.assertIn("/repos/o/code/releases/assets/66", pfade)
        self.assertFalse([pf for pf in pfade if "/actions/artifacts/" in pf], "kein Artefakt geladen")
        self.assertFalse(z["token_am_speicher"], "Token ging an das Umleitungsziel")
        for methode, pfad, auth in z["anfragen"]:
            if pfad.startswith("/repos/o/code/"):
                self.assertEqual(auth, "Bearer " + "L" * 30, pfad)

    def test_bauen_release_falsche_pruefsumme(self):
        """bauabbild.tar mit anderer Prüfsumme als im Auftrag: kein Bau, kein Release"""
        z = Github.zustand
        z["bau_releases"] = {"bauabbild-88": self.bau_tar}
        texte = self.auftrag_bis_fertig(25, bau_block(bauabbild_artefakt=None, bauabbild_release="bauabbild-88",
                                                      bauabbild_tar_sha256="1" * 64, bauabbild_manifest=self.bau_manifest))
        fertig = [t for t in texte if vl.MARKE_FERTIG in t]
        self.assertTrue(fertig and "rc=fehler" in fertig[0] and "bauabbild.tar hat nicht die Prüfsumme" in fertig[0], texte)
        self.assertNotIn("release", z)

    def test_bauen_release_unsicheres_tar(self):
        """bauabbild.tar mit Link bzw. Pfad nach außen: abgelehnt, nichts entpackt außerhalb"""
        z = Github.zustand
        for nr, art in ((26, "link"), (27, "pfad")):
            bt = io.BytesIO()
            with tarfile.open(fileobj=bt, mode="w") as t:
                info = tarfile.TarInfo("bzImage" if art == "link" else "../ausserhalb")
                if art == "link":
                    info.type = tarfile.SYMTYPE
                    info.linkname = "/etc/passwd"
                    t.addfile(info)
                else:
                    info.size = 1
                    t.addfile(info, io.BytesIO(b"x"))
            daten = bt.getvalue()
            z["bau_releases"] = {"bauabbild-88": daten}
            z["dateien"]["/speicher/bauabbild.tar"] = daten
            z["kommentare"] = {}
            with open(self.zustand_datei, "w") as f:
                f.write("freigabe=ja\npause=nein\nvms=2\nkerne=2\nram_mb=3072\n")
            with self.subTest(art=art):
                texte = self.auftrag_bis_fertig(nr, bau_block(bauabbild_artefakt=None, bauabbild_release="bauabbild-88",
                                                              bauabbild_tar_sha256=hashlib.sha256(daten).hexdigest(),
                                                              bauabbild_manifest=self.bau_manifest))
                fertig = [t for t in texte if vl.MARKE_FERTIG in t]
                self.assertTrue(fertig and "rc=fehler" in fertig[0] and "unsicherer Eintrag in bauabbild.tar" in fertig[0], texte)
                self.assertNotIn("release", z)
                self.assertFalse(os.path.exists(os.path.join(self.home, "ausserhalb")))

    def test_bauen_falsches_bauabbild(self):
        z = Github.zustand
        texte = self.auftrag_bis_fertig(23, bau_block(bauabbild_manifest="1" * 64))
        fertig = [t for t in texte if vl.MARKE_FERTIG in t]
        self.assertTrue(fertig and "rc=fehler" in fertig[0] and "bauabbild.sha256" in fertig[0], texte)
        self.assertNotIn("release", z)

    def app_auftrag(self, nr, quelle=None, **w):
        z = Github.zustand
        quelle = quelle if quelle is not None else self.quelle
        z["dateien"]["/speicher/quelle.tar.gz"] = quelle
        z["dateien"]["/speicher/bauabbild.zip"] = self.sr_zip
        z["quellen"] = {"app-quelle-probe-app-0123456789": quelle}
        werte = dict(bauabbild_manifest=self.sr_manifest, quelle_sha256=hashlib.sha256(quelle).hexdigest())
        werte.update(w)
        return self.auftrag_bis_fertig(nr, app_block(**werte))

    @unittest.skipUnless(einsperren.abi() >= 1, "Landlock fehlt im Kernel")
    def test_app_bauen(self):
        """App-Bau: Quelltext aus dem Release (Auftrags-Token, Umleitung ohne Token), Prüfsumme und Commit
        geprüft, Bau-Abbild mit sysroot.sqfs, bauvm.py --ziel app eingesperrt mit eigenem Zwischenspeicher
        je App, Ergebnis gegen app.sha256 geprüft als app.tar im Release vm-app-<issue>-<app>"""
        z = Github.zustand
        texte = self.app_auftrag(31)
        fertig = [t for t in texte if vl.MARKE_FERTIG in t]
        self.assertTrue(fertig and "rc=0" in fertig[0] and "art=app-bauen release=vm-app-31-probe-app" in fertig[0], texte)
        f = fertig[0]
        self.assertIn("TOKEN_ZU", f)
        self.assertIn("sysroot=sysroot-probe", f)
        self.assertIn(f"app=probe-app commit={APP_COMMIT}", f)
        self.assertIn("quelle=['app.conf', 'bauen.sh']", f)
        self.assertIn(os.path.join("app-cache", "probe-app"), f, "eigener Zwischenspeicher je App")
        kopf = dict(t.split("=", 1) for t in f.split("-->")[0].split() if "=" in t)
        self.assertEqual(kopf.get("version"), "1.2")
        self.assertEqual(hashlib.sha256(z["anhaenge"]["app.sha256"]).hexdigest(), kopf["manifest"])
        self.assertEqual(hashlib.sha256(z["anhaenge"]["app.tar"]).hexdigest(), kopf["tar_sha256"])
        with tarfile.open(fileobj=io.BytesIO(z["anhaenge"]["app.tar"])) as t:
            namen = sorted(m.name for m in t.getmembers() if m.isfile())
        self.assertEqual(namen, ["LIZENZEN/x.txt", "app.conf", "probe"])
        self.assertEqual(z["release"]["tag_name"], "vm-app-31-probe-app")
        self.assertTrue(os.path.exists(os.path.join(self.home, "app-cache", "probe-app", "probe")))
        self.assertFalse(os.path.exists(os.path.join(self.home, "bau-cache", "probe")), "Zwischenspeicher des Systembaus unberührt")
        self.assertFalse(z["token_am_speicher"], "Token ging an das Umleitungsziel")
        for methode, pfad, auth in z["anfragen"]:
            if pfad.startswith("/uploads/") or "/issues" in pfad or "/releases" in pfad:
                self.assertEqual(auth, "Bearer " + "A" * 30, pfad)

    def test_app_bauen_falsche_quelle(self):
        """Quelltext mit anderer Prüfsumme bzw. von einem anderen Commit: kein Bau, kein Release"""
        z = Github.zustand
        texte = self.app_auftrag(32, quelle_sha256="1" * 64)
        fertig = [t for t in texte if vl.MARKE_FERTIG in t]
        self.assertTrue(fertig and "rc=fehler" in fertig[0] and "Prüfsumme" in fertig[0], texte)
        self.assertNotIn("release", z)

    def test_app_bauen_anderer_commit(self):
        z = Github.zustand
        anders = github_tarball("1" * 40, [("app.conf", b"kennung = probe-app\n")])
        texte = self.app_auftrag(33, quelle=anders)
        fertig = [t for t in texte if vl.MARKE_FERTIG in t]
        self.assertTrue(fertig and "rc=fehler" in fertig[0] and "passt nicht zum Commit" in fertig[0], texte)
        self.assertNotIn("release", z)

    def test_app_bauen_ohne_sysroot(self):
        """Bau-Abbild ohne sysroot.sqfs: kein App-Bau"""
        z = Github.zustand
        z["quellen"] = {"app-quelle-probe-app-0123456789": self.quelle}
        texte = self.auftrag_bis_fertig(34, app_block(bauabbild_manifest=self.bau_manifest,
                                                      quelle_sha256=hashlib.sha256(self.quelle).hexdigest()))
        fertig = [t for t in texte if vl.MARKE_FERTIG in t]
        self.assertTrue(fertig and "rc=fehler" in fertig[0] and "sysroot.sqfs" in fertig[0], texte)
        self.assertNotIn("release", z)

    @unittest.skipUnless(einsperren.abi() >= 1, "Landlock fehlt im Kernel")
    def test_app_bauen_link_im_ergebnis(self):
        """Ein Link im App-Ordner (bauvm.py-Attrappe legt ihn an): nicht abgelegt"""
        z = Github.zustand
        quelle = github_tarball(APP_COMMIT, [("app.conf", b"kennung = probe-app\n"), ("link", b"")])
        texte = self.app_auftrag(35, quelle=quelle)
        fertig = [t for t in texte if vl.MARKE_FERTIG in t]
        self.assertTrue(fertig and "rc=fehler" in fertig[0] and "App nicht abgelegt" in fertig[0], texte)
        self.assertNotIn("release", z)

    def test_falsches_abbild_kein_test(self):
        z = Github.zustand
        z["issues"] = [{"number": 9, "title": "x", "state": "open", "user": {"login": "besitzer"},
                        "body": block(abbild_manifest="1" * 64, katalog="nein")}]
        p = self.laeufer()
        try:
            ok = self.warte(lambda: z["issues"][0]["state"] == "closed", 90)
        finally:
            with open(self.zustand_datei, "w") as f:
                f.write("freigabe=nein\n")
            aus = p.communicate(timeout=30)[0]
        self.assertTrue(ok, aus)
        texte = [k["body"] for k in z["kommentare"].get(9, [])]
        self.assertTrue(any("rc=fehler" in t and "Prüfsumme" in t for t in texte), texte)

    def auftrag_bis_fertig(self, nr, body, kvm="tcg", qemu=True):
        z = Github.zustand
        z["issues"] = [{"number": nr, "title": "x", "state": "open", "user": {"login": "besitzer"}, "body": body}]
        p = self.laeufer(kvm=kvm, qemu=qemu)
        try:
            ok = self.warte(lambda: z["issues"][0]["state"] == "closed", 90)
        finally:
            with open(self.zustand_datei, "w") as f:
                f.write("freigabe=nein\n")
            aus = p.communicate(timeout=30)[0]
        self.assertTrue(ok, aus)
        return [k["body"] for k in z["kommentare"].get(nr, [])]

    def test_ohne_qemu_ziel(self):
        """QEMU fehlt im Paket (kein System-QEMU, keine Werkzeug-App): Auftrag für diesen Rechner →
        rc=qemu mit Grund, kein Test; Ergebnis-Zweig wie bei rc=kvm"""
        self.zustand_rechner("eins")
        texte = self.auftrag_bis_fertig(12, block(abbild_manifest=self.manifest, katalog="nein", rechner="eins"), qemu=False)
        self.assertTrue(any(vl.MARKE_AN in t and "QEMU fehlt im Paket" in t for t in texte), texte)
        fertig = [t for t in texte if vl.MARKE_FERTIG in t]
        self.assertTrue(fertig and "rc=qemu" in fertig[0] and "im Store neu installieren" in fertig[0], texte)
        self.assertNotIn("QEMU des Systems", "\n".join(texte))

    def test_ohne_qemu_ohne_ziel(self):
        """QEMU fehlt im Paket: Auftrag ohne Ziel bleibt für andere Läufer liegen (kein Anspruch),
        die Statuszeile sagt, was fehlt"""
        import time
        z = Github.zustand
        z["issues"] = [{"number": 16, "title": "x", "state": "open", "user": {"login": "besitzer"},
                        "body": block(abbild_manifest=self.manifest, katalog="nein")}]
        p = self.laeufer(qemu=False)
        def status_ohne_qemu():
            try:
                with open(os.path.join(self.home, "laeufer.status")) as f:
                    return "OHNE QEMU" in f.read()
            except OSError:
                return False
        ok = self.warte(status_ohne_qemu, 30)
        time.sleep(2)
        with open(self.zustand_datei, "w") as f:
            f.write("freigabe=nein\n")
        aus = p.communicate(timeout=30)[0]
        self.assertTrue(ok, aus)
        self.assertIn("QEMU: FEHLT", aus)
        self.assertEqual(z["kommentare"].get(16, []), [], aus)
        self.assertEqual(z["issues"][0]["state"], "open")

    def test_ohne_kvm_kein_test(self):
        """VT-x aus (kein /dev/kvm): nicht still TCG, sondern rc=kvm mit Grund; Ergebnis-Zweig wird
        angelegt (gab es auf GitHub noch nicht: GET ref → 404)"""
        z = Github.zustand
        texte = self.auftrag_bis_fertig(11, block(abbild_manifest=self.manifest, katalog="nein"), kvm="fehlt")
        self.assertTrue(any("KVM NEIN" in t for t in texte), texte)
        fertig = [t for t in texte if vl.MARKE_FERTIG in t]
        self.assertTrue(fertig and "rc=kvm" in fertig[0] and "KVM nicht nutzbar" in fertig[0], texte)
        self.assertEqual(z["ref"]["ref"], "refs/heads/vm-laeufer-ergebnisse")
        self.assertEqual([e["path"] for e in z["baum"]["tree"]], ["11-abc123def0/zusammenfassung.txt"])
        self.assertNotIn("base_tree", z["baum"])
        self.assertFalse(any("/tarball/" in pfad for _, pfad, _ in z["anfragen"]), "ohne KVM nichts laden")

    def test_archiv_anderer_commit(self):
        z = Github.zustand
        z["dateien"]["/speicher/code.tar.gz"] = github_tarball(COMMIT, [("werkzeug/laeufer/lauf.py", b"--raum")], pax="f" * 40)
        texte = self.auftrag_bis_fertig(12, block(abbild_manifest=self.manifest, katalog="nein"))
        fertig = [t for t in texte if vl.MARKE_FERTIG in t]
        self.assertTrue(fertig and "rc=fehler" in fertig[0] and "passt nicht zum Commit" in fertig[0], texte)
        self.assertIn("Ergebnisse: Zweig", fertig[0])

    def zustand_rechner(self, name):
        with open(self.zustand_datei, "w") as f:
            f.write(f"freigabe=ja\npause=nein\nvms=2\nkerne=2\nram_mb=3072\nrechner={name}\n")

    def test_ziel_eigener_rechner(self):
        """Auftrag für diesen Rechner: angenommen (Anspruch nennt den Rechner)"""
        self.zustand_rechner("eins")
        texte = self.auftrag_bis_fertig(13, block(abbild_manifest=self.manifest, katalog="nein", rechner="eins"), kvm="fehlt")
        self.assertTrue(any("<!-- vm-laeufer:angenommen laeufer=" in t and "rechner=eins -->" in t for t in texte), texte)
        self.assertTrue(any(vl.MARKE_FERTIG in t and "rc=kvm" in t for t in texte), texte)

    def test_ziel_anderer_rechner(self):
        """Auftrag für einen anderen Rechner (oder Rechner ohne Namen): nicht anfassen"""
        import time
        z = Github.zustand
        for name in ("eins", ""):
            self.zustand_rechner(name)
            z["issues"] = [{"number": 14, "title": "x", "state": "open", "user": {"login": "besitzer"},
                            "body": block(abbild_manifest=self.manifest, katalog="nein", rechner="zwei")}]
            p = self.laeufer(kvm="fehlt")
            time.sleep(4)
            with open(self.zustand_datei, "w") as f:
                f.write("freigabe=nein\n")
            aus = p.communicate(timeout=30)[0]
            self.assertEqual(z["kommentare"].get(14, []), [], aus)
            self.assertEqual(z["issues"][0]["state"], "open")
            self.assertFalse(any("/issues/14/comments" in pfad for _, pfad, _ in z["anfragen"]),
                             "fremdes Ziel: nicht einmal die Kommentare lesen")

    def test_von_anderem_laeufer_angenommen(self):
        """Angenommen von einem anderen Läufer, noch nicht fertig: liegen lassen (nicht als
        abgebrochen melden – das darf nur der, der ihn hat)"""
        import time
        z = Github.zustand
        z["issues"] = [{"number": 15, "title": "x", "state": "open", "user": {"login": "besitzer"},
                        "body": block(abbild_manifest=self.manifest, katalog="nein")}]
        z["kommentare"][15] = [{"id": 50, "user": {"login": "besitzer"},
                                "body": "<!-- vm-laeufer:angenommen laeufer=ffffffffffffffff rechner=zwei -->\nangenommen"}]
        p = self.laeufer(kvm="fehlt")
        time.sleep(4)
        with open(self.zustand_datei, "w") as f:
            f.write("freigabe=nein\n")
        aus = p.communicate(timeout=30)[0]
        self.assertEqual(len(z["kommentare"][15]), 1, aus)
        self.assertEqual(z["issues"][0]["state"], "open")

    def test_eigener_anspruch_nach_neustart(self):
        """Eigener Anspruch ohne „fertig“ (Läufer wurde beendet): als abgebrochen melden"""
        z = Github.zustand
        with open(os.path.join(self.home, "laeufer-id"), "w") as f:
            f.write("0011223344556677\n")
        z["kommentare"][16] = [{"id": 60, "user": {"login": "besitzer"},
                                "body": "<!-- vm-laeufer:angenommen laeufer=0011223344556677 rechner=- -->\nangenommen"}]
        texte = self.auftrag_bis_fertig(16, block(abbild_manifest=self.manifest, katalog="nein"), kvm="fehlt")
        self.assertTrue(any(vl.MARKE_FERTIG in t and "rc=aus" in t for t in texte), texte)

    def test_zwei_laeufer_ein_auftrag(self):
        """Zwei Läufer (verschiedene Rechner) und ein Auftrag ohne Ziel, Ansprüche gleichzeitig:
        genau einer arbeitet, der andere zieht seinen Anspruch zurück"""
        z = Github.zustand
        z["schranke"] = threading.Barrier(2)
        z["issues"] = [{"number": 17, "title": "x", "state": "open", "user": {"login": "besitzer"},
                        "body": block(abbild_manifest=self.manifest, katalog="nein")}]
        home2 = os.path.join(self.d, "home2")
        os.makedirs(home2)
        p1 = self.laeufer(kvm="fehlt")
        p2 = self.laeufer(kvm="fehlt", home=home2)
        try:
            ok = self.warte(lambda: z["issues"][0]["state"] == "closed", 90)
            import time
            time.sleep(3)
        finally:
            with open(self.zustand_datei, "w") as f:
                f.write("freigabe=nein\n")
            aus = p1.communicate(timeout=30)[0] + p2.communicate(timeout=30)[0]
        self.assertTrue(ok, aus)
        texte = [k["body"] for k in z["kommentare"].get(17, [])]
        self.assertEqual(sum(1 for t in texte if vl.MARKE_FERTIG in t), 1, texte)
        self.assertEqual(sum(1 for t in texte if vl.MARKE_AN in t), 1, texte)
        self.assertEqual(len(z.get("geloescht", [])), 1, (texte, aus))
        self.assertIn("ein anderer Läufer war schneller", aus)

    def test_ohne_freigabe_nichts(self):
        with open(self.zustand_datei, "w") as f:
            f.write("freigabe=nein\n")
        p = self.laeufer()
        aus = p.communicate(timeout=30)[0]
        self.assertEqual(p.returncode, 0, aus)
        self.assertEqual(Github.zustand["anfragen"], [], "ohne Freigabe keine Anfrage an GitHub")

    def test_pause_keine_auftraege(self):
        import time
        with open(self.zustand_datei, "w") as f:
            f.write("freigabe=ja\npause=ja\n")
        p = self.laeufer()
        time.sleep(5)
        with open(self.zustand_datei, "w") as f:
            f.write("freigabe=nein\n")
        p.communicate(timeout=30)
        self.assertEqual(Github.zustand["anfragen"], [], "in der Pause keine Abfrage")
        with open(os.path.join(self.home, "laeufer.status")) as f:
            self.assertIn("beendet", f.read())


class EigenesQemu(unittest.TestCase):
    """Ab 1.9 bringt der Läufer QEMU selbst mit (qemu/ im Paket), keine Werkzeug-App"""

    def test_app_conf_ohne_werkzeug(self):
        conf = open(os.path.join(APP, "app.conf"), encoding="utf-8").read()
        self.assertNotRegex(conf, r"(?m)^werkzeuge\s*=")
        self.assertRegex(conf, r"(?m)^kvm\s*=\s*ja$")

    def test_qemu_ins_paket(self):
        """entpacken.conf legt das QEMU-Archiv nach qemu/; Quellen, Lizenzen, Bauanleitung liegen offen daneben"""
        ep = open(os.path.join(APP, "entpacken.conf"), encoding="utf-8").read()
        m = re.search(r"(?m)^entpacken\s*=\s*(laeufer-qemu-\S+\.tar\.xz)\s+sha256=([0-9a-f]{64})\s+nach=qemu$", ep)
        self.assertTrue(m, ep)
        archiv = os.path.join(APP, m.group(1))
        self.assertEqual(hashlib.sha256(open(archiv, "rb").read()).hexdigest(), m.group(2))
        with tarfile.open(archiv) as t:
            namen = set(t.getnames())
        for n in ("bin/qemu-system-x86_64", "bin/qemu-img", "share/qemu/bios-256k.bin",
                  "share/qemu/edk2-x86_64-code.fd", "share/qemu/edk2-i386-vars.fd", "quellen.json"):
            self.assertIn(n, namen)
        for n in ("QUELLEN.txt", "LIESMICH.txt", "bau/bauen.sh", "bau/geraete.mak", "LIZENZEN/qemu/COPYING"):
            self.assertTrue(os.path.isfile(os.path.join(APP, "qemu", n)), n)
        self.assertIn("community/qemu/", open(os.path.join(APP, "quelltext.conf"), encoding="utf-8").read())

    def test_umgebung(self):
        env = vl.qemu_umgebung({"PATH": "/usr/bin", "SAALBURG_WERKZEUG_QEMU": "/alt"}) if vl.qemu_ordner() else None
        if env is None:
            self.skipTest("qemu/ nicht entpackt (nur im gebauten Paket)")
        self.assertTrue(env["PATH"].startswith(os.path.join(vl.QEMU_ORDNER, "bin") + ":"))
        self.assertEqual(env["SAALBURG_QEMU"], os.path.join(vl.QEMU_ORDNER, "bin", "qemu-system-x86_64"))
        self.assertNotIn("SAALBURG_WERKZEUG_QEMU", env)


if __name__ == "__main__":
    unittest.main()
