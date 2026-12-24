"""Tests der App „zig“ (unittest, nur Standardbibliothek): sprechen mit dem MCP-Server und den
Befehlen des Terminals wie Claude und der Nutzer.

Auf Saalburg in der Sandbox der App:
  python3 -I -B -m unittest discover -v -s /daten/apps/zig/aktuell/tests
Arbeitet in $HOME der App (Dokumente/unittest-*). Einheitentests des Programms: quelle/bauen.sh.
"""
import json
import os
import shutil
import subprocess
import unittest

PAKET = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STANDARD, ANDERE = "0.17.1", "0.16.0"
HALLO = """const std = @import("std");
const builtin = @import("builtin");

pub fn main() void {
    std.debug.print("Hallo, Saalburg! Zig {s}\\n", .{builtin.zig_version_string});
}

test "addieren" {
    try std.testing.expectEqual(@as(u32, 4), 2 + 2);
}
"""


class Mcp:
    """MCP-Server als Kindprozess, eine JSON-Zeile hin, eine zurück."""

    def __init__(self):
        self.p = subprocess.Popen([os.path.join(PAKET, "werkzeug", "zig-app"), "mcp"],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        self.nr = 0

    def anfrage(self, methode, params=None):
        self.nr += 1
        n = {"jsonrpc": "2.0", "id": self.nr, "method": methode}
        if params is not None:
            n["params"] = params
        self.p.stdin.write(json.dumps(n) + "\n")
        self.p.stdin.flush()
        while True:
            antwort = json.loads(self.p.stdout.readline())
            if antwort.get("id") == self.nr:
                return antwort

    def werkzeug(self, name, **argumente):
        erg = self.anfrage("tools/call", {"name": name, "arguments": argumente})["result"]
        return erg["content"][0]["text"], erg.get("isError", False)

    def ende(self):
        self.p.stdin.close()
        self.p.wait(timeout=10)
        self.p.stdout.close()


class TestZig(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.doku = os.path.join(os.environ["HOME"], "Dokumente")
        cls.projekt = f"unittest-{os.getpid()}"
        cls.ordner = os.path.join(cls.doku, cls.projekt)
        cls.mcp = Mcp()
        cls.mcp.werkzeug("projekte")  # legt die Dokumente an
        os.makedirs(cls.ordner)

    @classmethod
    def tearDownClass(cls):
        cls.mcp.werkzeug("cache_leeren", projekt=cls.projekt)
        cls.mcp.ende()
        shutil.rmtree(cls.ordner, ignore_errors=True)

    def gut(self, name, **argumente):
        text, fehler = self.mcp.werkzeug(name, **argumente)
        self.assertFalse(fehler, text)
        return text

    def schlecht(self, name, **argumente):
        text, fehler = self.mcp.werkzeug(name, **argumente)
        self.assertTrue(fehler, text)
        return text

    def datei(self, rel, inhalt, rechte=0o644):
        pfad = os.path.join(self.ordner, rel)
        os.makedirs(os.path.dirname(pfad), exist_ok=True)
        with open(pfad, "w") as f:
            f.write(inhalt)
        os.chmod(pfad, rechte)
        return f"{self.projekt}/{rel}"

    def test_0_paket(self):
        for ordner in ("zig-0.17", "zig"):
            self.assertTrue(os.access(os.path.join(PAKET, ordner, "zig"), os.X_OK), ordner)
            self.assertTrue(os.path.isfile(os.path.join(PAKET, ordner, "lib", "std", "std.zig")), ordner)
            self.assertFalse(os.access(os.path.join(PAKET, ordner), os.W_OK), ordner)
        self.assertEqual([n for n in os.listdir(PAKET) if n.endswith(".tar.xz")], [])
        # Pfad für Apps mit `werkzeuge = zig >=1.1`: derselbe Compiler wie in Version 1.1
        v = subprocess.run([os.path.join(PAKET, "zig", "zig"), "version"], capture_output=True, text=True)
        self.assertEqual(v.stdout.strip(), ANDERE)

    def test_1_protokoll(self):
        init = self.mcp.anfrage("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                               "clientInfo": {"name": "test", "version": "1"}})
        self.assertEqual(init["result"]["serverInfo"], {"name": "zig", "version": STANDARD})
        self.assertIn("app datei kopieren", init["result"]["instructions"])
        namen = {w["name"] for w in self.mcp.anfrage("tools/list")["result"]["tools"]}
        self.assertEqual(namen, {"zig_version", "projekte", "zig_bauen", "zig_test", "programm_ausfuehren",
                                 "zig_fmt", "zig", "cache_leeren"})
        self.assertIn("error", self.mcp.anfrage("tools/call", {"name": "gibt_es_nicht", "arguments": {}}))
        self.assertIn("unbekannt", self.schlecht("zig_bauen", projekt="x", unbekannt=1))
        self.assertIn("projekt", self.schlecht("zig_bauen"))

    def test_2_pfade(self):
        os.symlink("/etc", os.path.join(self.ordner, "raus"))
        os.makedirs(os.path.join(self.ordner, ".Papierkorb", "x"))
        for pfad in ("../../etc", f"{self.projekt}/../../x", "/../etc", f"{self.projekt}/raus"):
            self.assertIn("nicht in den Dokumenten", self.schlecht("zig_bauen", projekt=pfad), pfad)
        self.assertIn("Papierkorb", self.schlecht("zig_bauen", projekt=f"{self.projekt}/.Papierkorb/x"))
        self.assertIn("Nullzeichen", self.schlecht("zig_bauen", projekt=f"{self.projekt}\0x"))
        self.assertIn("Nullzeichen", self.schlecht("zig", argumente=["version\0x"]))

    def test_3_grenzen(self):
        self.datei("skript/zig-out/bin/s", '#!/bin/sh\nread x; echo "[$x]"; exit 3\n', 0o755)
        self.datei("skript/schlaf", "#!/bin/sh\necho los; sleep 60\n", 0o755)
        self.datei("skript/lang", "#!/bin/sh\ni=0; while [ $i -lt 9000 ]; do echo zeile-$i; i=$((i+1)); done\n")
        p = self.projekt + "/skript"
        text = self.schlecht("programm_ausfuehren", projekt=p, eingabe="hallo\n")
        self.assertIn("[hallo]", text)
        self.assertIn("Rückgabewert 3", text)
        text = self.schlecht("programm_ausfuehren", projekt=p, programm="schlaf", zeitlimit_s=1)
        self.assertIn("ABGEBROCHEN", text)
        self.assertIn("los", text)
        text = self.gut("programm_ausfuehren", projekt=p, programm="lang")
        self.assertIn("chmod u+x", text)
        self.assertIn("ausgelassen", text)
        self.assertLess(len(text), 41_000)
        self.schlecht("zig", argumente=["version"], zeitlimit_s=3601)

    def test_4_fassung(self):
        text = self.gut("zig_version")
        self.assertIn(f"zig {STANDARD} ", text)
        self.assertIn(f"zig {ANDERE} ", text)
        self.assertIn(f"{STANDARD}\n", self.gut("zig", argumente=["version"]) + "\n")
        self.assertIn(f"\n{ANDERE}", self.gut("zig", argumente=["version"], version=ANDERE))
        self.schlecht("zig", argumente=["version"], version="0.15.0")
        self.datei("fest/.zig-version", "# Fassung\n0.16\n")
        self.datei("fest/unter/x.zig", "//\n")
        fest = self.projekt + "/fest"
        self.assertIn(f"\n{ANDERE}", self.gut("zig", argumente=["version"], ordner=fest + "/unter"))
        self.assertIn(f"\n{STANDARD}", self.gut("zig", argumente=["version"], ordner=fest, version=STANDARD))
        self.datei("fehl/.zig-version", "0.15.2\n")
        self.assertIn("0.15.2", self.schlecht("zig", argumente=["version"], ordner=self.projekt + "/fehl"))
        # Befehle des Terminals
        def lauf(befehl, ordner):
            r = subprocess.run([os.path.join(PAKET, "befehle", befehl), "version"], cwd=ordner, capture_output=True, text=True)
            return r.returncode, r.stdout.strip()
        self.assertEqual(lauf("zig", self.ordner), (0, STANDARD))
        self.assertEqual(lauf("zig", os.path.join(self.ordner, "fest", "unter")), (0, ANDERE))
        self.assertEqual(lauf("zig-0.17", os.path.join(self.ordner, "fest")), (0, STANDARD))
        self.assertEqual(lauf("zig-0.16", self.ordner), (0, ANDERE))
        self.assertEqual(lauf("zig", os.path.join(self.ordner, "fehl"))[0], 1)

    def bauen_und_testen(self, fassung):
        """Neues Projekt mit build.zig und eine einzelne Datei, beide mit dieser Fassung"""
        kurz = fassung.replace(".", "")
        p = f"{self.projekt}/p{kurz}"
        self.gut("zig", argumente=["init"], ordner=p, version=fassung, zeitlimit_s=3600)
        self.datei(f"p{kurz}/.zig-version", fassung + "\n")
        text = self.gut("zig_bauen", projekt=p, ziel="saalburg", optimierung="ReleaseSafe", zeitlimit_s=3600)
        self.assertIn("zig-out/bin/", text)
        self.assertIn(f"Zig {fassung}", text)
        self.gut("programm_ausfuehren", projekt=p, zeitlimit_s=60)
        self.gut("zig_test", projekt=p, zeitlimit_s=3600)
        d = self.datei(f"d{kurz}/hallo.zig", HALLO)
        self.gut("zig_fmt", projekt=d, version=fassung)
        self.gut("zig_bauen", projekt=d, version=fassung, zeitlimit_s=3600)
        self.assertIn(f"Hallo, Saalburg! Zig {fassung}", self.gut("programm_ausfuehren", projekt=f"{self.projekt}/d{kurz}"))
        self.gut("zig_test", projekt=d, version=fassung, filter="addieren", zeitlimit_s=3600)
        kaputt = self.datei(f"d{kurz}/kaputt.zig", "pub fn main() void { undefinierter_name(); }\n")
        self.assertIn("undefinierter_name", self.schlecht("zig_bauen", projekt=kaputt, version=fassung))
        # keine Caches in den Dokumenten
        for o in (f"d{kurz}", f"p{kurz}"):
            self.assertFalse(os.path.exists(os.path.join(self.ordner, o, ".zig-cache")), o)

    def test_5_standard(self):
        self.bauen_und_testen(STANDARD)

    def test_6_andere(self):
        self.bauen_und_testen(ANDERE)


if __name__ == "__main__":
    unittest.main()
