"""Farben, Schrift und Größe von Saalburg für Theatrums eigene Seiten."""
import re

DATEIEN = ("/daten/system/aussehen/saalburg.conf", "/usr/lib/osproto/aussehen/saalburg.conf")
# Ausweichwerte laut PLATTFORM.md, Abschnitt 5
VORGABE = {
    "grund": "#111218", "karte": "#1a1b26", "flaeche_hoch": "#24283b", "rahmen": "#2a2e42",
    "text": "#c0caf5", "text_hell": "#f2f4fb", "text_gedaempft": "#8089b0",
    "akzent": "#7aa2f7", "akzent_hell": "#9db8fa", "akzent_text": "#0c0d13",
    "erfolg": "#9ece6a", "warnung": "#e0af68", "fehler": "#f7768e", "skalierung": "1.00",
}


def laden(dateien=DATEIEN):
    werte = dict(VORGABE)
    for d in dateien:
        try:
            with open(d, encoding="utf-8") as f:
                zeilen = f.read().splitlines()
        except (OSError, UnicodeDecodeError):
            continue
        for z in zeilen:
            k, t, v = z.partition("=")
            k, v = k.strip(), v.strip()
            muster = r"\d(\.\d+)?" if k == "skalierung" else r"#[0-9a-fA-F]{6}"
            if t and k in VORGABE and re.fullmatch(muster, v):
                werte[k] = v
        break
    return werte


def skalierung(werte):
    return min(max(float(werte["skalierung"]), 0.5), 3.0)
