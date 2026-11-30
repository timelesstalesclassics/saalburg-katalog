# Saalburg – System-Updates

Dieser Zweig enthält die Teile des Systemabbilds (`teile/<sha256>`, im Mittel ~1 MB) und das
noch unsignierte Manifest (`eingang/manifest.txt`). Erzeugt mit `app system veroeffentlichen`.
Der Ablauf „System freigeben“ prüft alle Teile und legt das signierte Manifest als
`system/aktuell.osm` im Zweig `veroeffentlicht` ab. Neue Versionen fügen nur neue Teile hinzu.

## Quellenliste (fremde Software)

Zu jeder Version liegt unter `quellen/<version>/` eine automatisch erzeugte Quellenliste:
`QUELLEN.md` (lesbar) und `quellen.json` (maschinenlesbar) – jedes enthaltene fremde Paket mit
Version, Lizenz, Bezugsquelle des Quelltexts (Alpine-aports-Commit mit APKBUILD und Patches,
Original-Archive mit SHA-512, Kernel von kernel.org) und ein schriftliches Angebot, den
Quelltext auf Anfrage bereitzustellen. Anfragen als Issue in diesem Repository.
Daneben: `kernel.config` (Konfiguration des mitgelieferten Kernels) und `LIZENZEN/` (Lizenztexte
der Bestandteile: Alpine-Pakete, Python-Pakete, SPDX-Volltexte, Firmware).
