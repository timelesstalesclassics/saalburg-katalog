"""Gibt es ein Sicherheitsupdate für den Browser im Paket?

Theatrum sieht höchstens einmal am Tag in Debians öffentlicher Paketliste nach (HTTPS, es wird
nichts übermittelt). Es lädt und installiert nichts: Ein neuer Browser kommt nur mit einem
Update der App. Das Ergebnis dient allein der Warnung im Fenster.
"""
import json
import os
import re
import time

import widevine

LISTE = "https://deb.debian.org/debian-security/dists/trixie-security/main/binary-amd64/Packages.xz"
ABSTAND = 86400
MAX = 16 << 20


def zahlen(version):
    return tuple(int(z) for z in version.split("."))


def aus_liste(text):
    """Höchste Upstream-Version von chromium in einer Debian-Paketliste oder None."""
    gefunden = []
    for absatz in text.split("\n\n"):
        if re.search(r"^Package: chromium$", absatz, re.M):
            m = re.search(r"^Version: (\d+(?:\.\d+){3})-", absatz, re.M)
            if m:
                gefunden.append(m[1])
    return max(gefunden, key=zahlen, default=None)


def abfragen():
    import lzma
    with widevine._oeffner().open(LISTE, timeout=60) as r:
        roh = r.read(MAX + 1)
    if len(roh) > MAX:
        raise ValueError("Paketliste zu groß")
    return aus_liste(lzma.LZMADecompressor().decompress(roh, 8 * MAX).decode("utf-8", "replace"))


def neuer(eigene, ordner, frage=abfragen, jetzt=time.time):
    """Neuere Version oder None. Ohne Netz gilt, was zuletzt bekannt war."""
    datei = os.path.join(ordner, "browserstand.json")
    bekannt, wann = None, 0
    try:
        with open(datei, encoding="ascii") as f:
            d = json.load(f)
        if re.fullmatch(r"\d+(\.\d+){3}", d["version"]):
            bekannt, wann = d["version"], float(d["zeit"])
    except (OSError, ValueError, KeyError, TypeError):
        pass
    if not 0 <= jetzt() - wann < ABSTAND:
        try:
            bekannt = frage() or bekannt
            if bekannt:
                with open(datei + ".neu", "w", encoding="ascii") as f:
                    json.dump({"version": bekannt, "zeit": jetzt()}, f)
                os.replace(datei + ".neu", datei)
        except Exception:  # noqa: BLE001 – die Prüfung darf die App nie stören
            pass
    return bekannt if bekannt and zahlen(bekannt) > zahlen(eigene) else None
