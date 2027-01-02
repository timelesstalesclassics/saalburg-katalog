# Saalburg für App-Entwickler

Was eine App auf Saalburg vorfindet, was sie darf und wie sie sich gut einfügt.
Diese Beschreibung stammt aus dem Code von Saalburg, sie zeigt nicht den Code selbst.
**Stand: Saalburg 202701022028.**

Regeln für dieses Repo (Ablauf, Store, `aussehen.css`) stehen in `CLAUDE.md` und `README.md`.
Ändert sich in Saalburg etwas, das Apps betrifft, wird diese Datei mitgezogen.

---

## 1. Überblick

| | |
|---|---|
| Kernel | Linux 6.18 (eigene Konfiguration, x86_64) |
| Basis | Alpine Linux 3.24, **musl** libc 1.2.6. glibc-Programme laufen nicht. |
| Init | eigenes Init-Programm (kein systemd, kein OpenRC, **kein D-Bus**; nur für Chromium spielt der Schlüsseldienst einen Sitzungsbus mit genau einem Dienst, Abschnitt 10) |
| Oberfläche | eigener Compositor (Zig) mit eigenem Wayland-Server, Terminal-Emulator und Systemseiten |
| Zielgerät | Mini-PC mit Intel N100 (Grafik i915), 16 GB RAM, SSD |
| Sprache/Zeit | `LANG=C.UTF-8` (keine weiteren Locales), `TZ=Europe/Berlin`, deutsche Tastaturbelegung |

Der Bildschirm ist in **Plätze** geteilt: Vollbild, 1:1 oder 1:1 mit Leiste unten. Eine App
bekommt immer genau einen Platz in voller Größe. Die Größe bestimmt die Oberfläche, nicht die App.

---

## 2. App-Arten und Start

Eine App ist ein Ordner `apps/<kennung>/` mit `app.conf` (Angaben siehe `README.md`).
Installiert liegt er unter `/daten/apps/<kennung>/aktuell/`, root gehört er und für die App ist
er **nur lesbar**.

| `art` | Was startet | Ein- und Ausgabe |
|---|---|---|
| `terminal` | `start` per `/bin/sh -c` in einem Terminal der Oberfläche | Pseudo-Terminal, `TERM=xterm-256color` |
| `programm` | `start` per `/bin/sh -c`, eigenes Wayland-Fenster | stdin, stdout und stderr auf `/dev/null`; Protokoll bitte selbst nach `$HOME` schreiben |
| `web` | Chromium im App-Modus mit `url` (nur `https://` oder lokal `http://127.0.0.1`, `http://localhost`) | eigenes Chromium-Profil je App |

Eine Terminal-App mit `laeufer = ja` läuft ohne Terminal und ohne Fenster, nur solange der
Nutzer sie freigibt (Läufer-App, Abschnitt 18, ab Saalburg 202611261345).

Eine Terminal-App oder ein Programm kann zusätzlich einen **Dienst** haben (`dienst = <befehl>`,
ab Saalburg 202612191946): einen Teil ohne Fenster, der dauerhaft läuft – auch wenn das Fenster
zu ist (Abschnitt 8, „App-Dienst“).

Eine weitere Art, `browser`, gibt es nur für den mitgelieferten Browser (Abschnitt 10); die
Kennung `browser` ist für ihn reserviert, Pakete damit lehnt die App-Verwaltung ab (ab Saalburg 202611231841).

Auch die Kennungen der übrigen **mitgelieferten Apps** sind belegt: die Programme des Systems
(`terminal`, `claude`, `claudedesktop`, `systemmonitor`, `appstore`, `einstellungen`, `dateien`,
`testplatz`) und einzelne mitgelieferte Web-Apps. Welche es gibt, zeigt
`ls /usr/share/osproto/apps/` auf einem Saalburg (Dateiname = Kennung). Ein Paket mit einer
solchen Kennung lehnt die App-Verwaltung ab („Kennung … gehört einer mitgelieferten App“),
`katalog_bauen.py --pruefen` die Programme des Systems schon vorher. Eine Katalog-App für einen
Dienst, den Saalburg schon als Web-App mitbringt, nimmt deshalb eine eigene Kennung **und einen
eigenen Namen**: Tippen in der Übersicht findet sonst zuerst die mitgelieferte App. Sie läuft
dann neben ihr, mit eigenem Profil (eigene Anmeldung); die mitgelieferte App und ihre Daten
bleiben unverändert.

Die Art `laufzeit` (ab Saalburg 202612052325) haben nur Engines, die Saalburg selbst herausgibt –
heute die Browser-Engine `chromium` (Abschnitt 21). Eine Laufzeit startet nie selbst und hat
keine Rechte; Web-Apps, der Browser und Claude nutzen sie. Die Kennung `chromium` ist dafür
reserviert.

Saalburg zählt Längen in der `app.conf` in Bytes (UTF-8; ein Umlaut sind 2, „ “ und – je 3):
`beschreibung` höchstens 200, `name` 39, `symbol` 7, `url`, `start`, `verbindung` und `dienst` je
255. `|` ist nicht erlaubt. `katalog_bauen.py --pruefen` zählt genauso. Programmdateien adressiert
man absolut: `exec /daten/apps/<kennung>/aktuell/<datei>`.

### Kategorie (`kategorie`, ab Saalburg 202612031216)

Saalburg ordnet die Apps nach festen Kategorien – in der Übersicht (Windows-Taste), in
Einstellungen → Apps & Rechte und im App-Store gleich:

| `kategorie` | Für |
|---|---|
| `Büro` | Texte, Tabellen, Notizen, Rechnen, Buchhaltung |
| `Kommunikation` | Mail, Messenger |
| `Medien` | Video, Musik, Bilder, Sprachausgabe |
| `Einkaufen` | Online-Shops, Marktplätze, Bestellungen (ab Saalburg 202612150012, siehe unten) |
| `Spiele` | Spiele |
| `Werkstatt` | Maschinensteuerung, CAD/CAM, Bauwesen |
| `Entwicklung` | Programmieren, Code-Plattformen, KI-Werkzeuge mit Fenster |
| `System` | Werkzeuge für den Rechner selbst (z. B. Läufer); Laufzeiten (`art = laufzeit`, Abschnitt 21) |
| `Claude-Werkzeuge` | Programme für Claude (nur mit `werkzeug = ja`, Abschnitt 19): keine Kachel in der Übersicht, freigegeben unter Einstellungen → Claude |

- Im öffentlichen Katalog ist `kategorie` in der `app.conf` **Pflicht** und muss genau einer
  dieser Namen sein (Schreibweise wie in der Tabelle); `katalog_bauen.py --pruefen` lehnt eine
  fehlende oder unbekannte Kategorie ab. `store/<kennung>/info.conf` darf sie wiederholen, nur
  gleich.
- Fehlt sie oder ist sie unbekannt (ältere oder private Apps), steht die App unter
  „Sonstiges“. Die mit Saalburg gelieferten Apps stehen unter „System“.
- `Einkaufen` gibt es ab Saalburg 202612150012. Ältere Systeme kennen den Namen nicht,
  installieren die App trotzdem und zeigen sie unter „Sonstiges“ (im App-Store unter „Weitere
  Apps“). Eine App mit `kategorie = Einkaufen` braucht dafür also **keine** Mindestversion.
- Übersicht: Abschnitte „Offen“, „System“, dann Büro, Kommunikation, Medien, Einkaufen, Spiele,
  Werkstatt, Entwicklung, „Sonstiges“ und
  „Aufteilung“ – nur Abschnitte mit Apps. Innerhalb sortiert `reihe` (kleiner zuerst, sonst
  50), dann der Name wie ein Mensch liest: Groß/klein egal, Ä wie A, Ö wie O, Ü wie U, ß wie
  ss. Tippen filtert sofort nach Name und Kennung. Kacheln fallen nicht mehr still weg; wären es
  mehr Apps, als Saalburg führt, nennt die Hinweiszeile die Zahl.
- Ältere Saalburg-Versionen lesen `kategorie` nur für die Store-Seite.

### Kennung, Gruppen, Umgebung

- **Eigene Linux-Kennung je App**: Die UID wird beim ersten Start vergeben (ab 20000) und
  bleibt dann fest. GID wie UID.
- **Zusatzgruppen**: `wayland` (9000), mit Recht `ton` zusätzlich `audio` (18), mit
  eingeschaltetem Recht `kvm` zusätzlich `kvm` (34, ab Saalburg 202611260908), mit
  eingeschaltetem Recht `kamera` zusätzlich `kamera` (9011, ab Saalburg 202611302023), für Web-Apps
  und mit `schluesseldienst = ja` zusätzlich `schluesselbus` (9012, ab Saalburg 202612240615). Mehr gibt
  es nicht: kein `video`, kein `input`.
- **Arbeitsordner beim Start**: `$HOME`.
- **Umgebung** (vollständig, sonst nichts):

  | Variable | Wert |
  |---|---|
  | `HOME` | `/daten/appdaten/<kennung>` |
  | `USER`, `LOGNAME` | `<kennung>` |
  | `XDG_RUNTIME_DIR` | `/run/user/<uid>` |
  | `TMPDIR` | `/tmp` (eigenes `/tmp` der App, siehe 3) ¹ |
  | `XDG_CACHE_HOME` | `$HOME/.cache` |
  | `PATH` | `/usr/local/bin:/usr/bin:/bin` |
  | `LANG` | `C.UTF-8` |
  | `TZ` | `Europe/Berlin` |
  | `TERM` | `xterm-256color` |
  | `WAYLAND_DISPLAY` | `/run/wayland/wayland-0` (absoluter Pfad) |
  | `SHELL` | `/bin/sh` |
  | `SAALBURG_DIENST` | `/run/wayland/saalburg-dienst`: Dienst der Oberfläche (Öffnen, Speichern, Meldungen, Drucken, siehe 3) ¹ |
  | `SAALBURG_APP_SOCKET` | `$XDG_RUNTIME_DIR/app.sock`: Kanal zwischen laufender App und ihrem MCP-Server (siehe 9) ¹ |
  | `SAALBURG_WERKZEUG_<KENNUNG>` | nur mit `werkzeuge = …`: Ordner der genutzten Version der Werkzeug-App, z. B. `SAALBURG_WERKZEUG_ZIG=/daten/apps/zig/1.1` (Kennung groß, `-` wird `_`; Abschnitt 19, ab Saalburg 202611261611) |
  | `DBUS_SESSION_BUS_ADDRESS` | nur mit `schluesseldienst = ja`: `unix:path=/run/schluessel/bus` (Schlüsseldienst, Abschnitt 10; ab Saalburg 202612240615) |

  ¹ ab Saalburg 202611230126 (Abschnitt 13); vorher `TMPDIR=/daten/appdaten/<kennung>/tmp`.

  Web-Apps setzen zusätzlich `XDG_CONFIG_HOME=$HOME/.config` und
  `DBUS_SESSION_BUS_ADDRESS=unix:path=/run/schluessel/bus` (Schlüsseldienst, Abschnitt 10;
  vor Saalburg 202611261259 `disabled:`), ihre Downloads und Dokumente zeigen auf
  `$HOME/Dokumente`.

### Terminal-Apps

Der Terminal-Emulator ist xterm-256color-kompatibel, genug für bash, nano, less und Claude Code:
- 256 Farben und Truecolor, fett, kursiv, unterstrichen, invers, durchgestrichen;
- zweiter Bildschirm und Verlauf;
- breite Zeichen und Zeilenumbruch;
- Einfügen mit Bracketed Paste (Modus 2004): Saalburg setzt die Klammern `ESC[200~` … `ESC[201~`
  nur, solange das Programm Zeichen für Zeichen liest (Terminal nicht im Zeilenmodus, also ohne
  `ICANON`). Bleibt der Modus stehen, weil ein Programm endet, ohne ihn zurückzusetzen, und liest
  danach eines im Zeilenmodus (Shell ohne Zeilen-Editor, `read`, ein Skript), kommt der Text ohne
  Klammern an (ab Saalburg 202612222018; vorher mit, der erste und der letzte eingefügte Befehl
  scheiterten). Programme, die den Modus selbst setzen (readline, Claude Code, nano, vim), merken
  keinen Unterschied.

Schließt der Nutzer das Fenster, bekommt das Programm `SIGHUP`.

---

## 3. Dateisystem aus Sicht der App

Landlock sperrt alles, was nicht ausdrücklich freigegeben ist:

| Pfad | Recht |
|---|---|
| `/usr`, `/lib`, `/bin`, `/sbin`, `/etc` | lesen, ausführen |
| `/sys`, `/dev` (Verzeichnisse), `/var/cache/fontconfig` | lesen |
| `/proc` | lesen, eigene Einträge schreiben |
| `/run/netz` (DNS) | lesen |
| `/daten/system/schrift` (Schriftwahl, fontconfig) | lesen |
| `/daten/system/aussehen` (Aussehen für native Apps, Abschnitt 5; ab Saalburg 202611240808) | lesen |
| `/dev/null`, `zero`, `full`, `random`, `urandom`, `tty`, `ptmx`, `/dev/pts` | lesen, schreiben |
| `/dev/shm` | lesen, schreiben, anlegen (ohne Ausführen) |
| `/daten/apps/<kennung>` (Paket) | lesen, ausführen |
| `/daten/apps/<werkzeug>/<version>` (nur die Werkzeuge aus `werkzeuge`, genau die genutzte Version; Abschnitt 19) | lesen, ausführen |
| `$HOME` = `/daten/appdaten/<kennung>` | alles außer Gerätedateien |
| `$XDG_RUNTIME_DIR` = `/run/user/<uid>` | alles außer Gerätedateien |
| `/tmp` (eigenes, siehe unten) | alles außer Gerätedateien |
| `/dev/dri/renderD*` (Render-Knoten; nie `card*`/KMS) | nur mit Recht `gpu` (vor 202611241046: ganz `/dev/dri`, `card*` gehört aber der Gruppe video) |
| `/dev/snd`, `/daten/system/ton` | nur mit Recht `ton` (siehe 6) |
| `/dev/kvm` | nur mit eingeschaltetem Recht `kvm` (Abschnitt 17, ab Saalburg 202611260908); `/dev/kvm` gehört `root:kvm` mit `0660` |
| `/dev/video*` (Kameras: `/dev/video0` … `/dev/video63`) | lesen, schreiben, ioctl nur mit eingeschaltetem Recht `kamera` (ab Saalburg 202611302023); die Knoten gehören `root:kamera` mit `0660`. Freigegeben sind die Knoten, die beim Start der App da sind: eine später eingesteckte Kamera sieht die App erst nach einem Neustart. `/sys/class/video4linux` ist wie ganz `/sys` lesbar. Nie: `/dev/media*` (nur root), `/dev/v4l-subdev*`, Mikrofon |
| `/run/schluessel` (Schlüsseldienst) | nur Web-Apps und Programme mit `schluesseldienst = ja` (Abschnitt 10; ab Saalburg 202612240615, davor war der Socket für jede App erreichbar, aber nicht zugesagt) |
| `ordner = /daten/x, /daten/y (lesen)` | schreiben bzw. lesen; nur unter `/daten`, nie unter `/daten/claude`, `/daten/system`, `/daten/appdaten`, `/daten/apps`; höchstens 4 |

**Nicht** erreichbar sind unter anderem das `/tmp` des Systems, `/daten/claude`, die Daten
anderer Apps und der Rest von `/run`.

**Eigenes `/tmp`**: Jede App hat einen eigenen Mount-Namensraum, in dem `$HOME/tmp` über `/tmp`
liegt (`nosuid`, `nodev`). App und ihr MCP-Server (Abschnitt 9) sehen dasselbe `/tmp`. Es wird
geleert, wenn die App startet und nichts von ihr läuft. Einhängungen des Systems (z. B.
USB-Sticks) kommen im Namensraum weiter an; was die App sieht, ändert sich sonst nicht.

Feste Unterordner in `$HOME`, die die Oberfläche anlegt (Rechte 0700):
- `tmp/`: liegt als `/tmp` vor der App;
- `Dokumente/`: **der einzige Ordner, der geteilt werden kann** (siehe unten).

### Dateien zwischen Apps, Claude und Nutzer

Saalburg folgt iOS: Jede App teilt nur `$HOME/Dokumente`, der Rest bleibt privat.
- **Übertragen** wird über den Dateidienst, nie über gemeinsame Ordner. Der Nutzer nutzt dafür
  die Dateien-App (Windows-Taste+E), Claude `app datei …`.
- **Claude** sieht die Dokumente einer App nur, wenn der Nutzer sie in den Einstellungen
  freigibt (Spalte „Dokumente“). Ohne Freigabe fragt Saalburg bei jedem Zugriff am Bildschirm.
- **Downloads** von Web-Apps landen in `Dokumente`. Zum Hochladen wählt man im Dateidialog
  `Dokumente` (dort als Lesezeichen); Dateien von anderswo holt der Nutzer mit
  Windows-Taste+O in die Dokumente der App mit Fokus.
- **Öffnen und Speichern** für eigene Programme: über den Dienst der Oberfläche (unten). Der
  Nutzer wählt in Saalburgs Dateien-Seite, übertragen wird über den Dateidienst. Die App sieht
  nie fremde Pfade, nur ihre Kopie in `Dokumente`.
- **Gelöscht** wird in `.Papierkorb` des Bereichs, erst das Leeren des Papierkorbs ist
  endgültig.

### Dienst der Oberfläche: Öffnen, Speichern, Meldungen, Drucken, „nicht unterbrechen“

Ein Unix-Socket unter `$SAALBURG_DIENST` (nur für Apps in der Sandbox; die Oberfläche erkennt
die App an ihrem Prozess). Kein xdg-desktop-portal: Saalburg hat keinen D-Bus, und das Portal
gäbe Apps Pfade außerhalb ihrer `Dokumente`.

Am einfachsten über den Befehl `saalburg` oder das Python-Modul:

```sh
pfad=$(saalburg oeffnen "Bild wählen")        # Kopie in ~/Dokumente; Rückgabe 1 = abgebrochen
saalburg speichern export.pdf "Export sichern" # Datei aus ~/Dokumente an einen gewählten Ort
saalburg melden "Fertig" "Export abgeschlossen"
saalburg drucken ~/Dokumente/bericht.pdf       # Recht drucken, Bestätigung am Bildschirm
saalburg beschaeftigt an "Programm läuft"      # Recht unterbrechung_sperren (Abschnitt 8); aus: saalburg beschaeftigt aus
saalburg link https://example.org/hilfe        # Leiste: ein Klick des Nutzers öffnet den Browser (ab 202612222018)
xdg-open https://example.org/hilfe             # dasselbe (ab 202612222018); andere Ziele: Rückgabe 3
notify-send "Titel" "Text"                     # geht als Meldung (Optionen werden übergangen)
```

```python
import sys; sys.path.insert(0, "/usr/lib/osproto")
import saalburg_dienst as sb   # oeffnen(titel), speichern(datei, titel), melden(titel, text), drucken(pfad),
                               # beschaeftigt(an, grund) – liefert bei an „HH:MM“ (gilt bis)
                               # link(url) – True, wenn die Adresse auch in der Zwischenablage liegt
```

Rückgabe von `saalburg`: 0 = OK (Pfad bzw. Ziel auf stdout), 1 = abgebrochen, 2 = Fehler
(Grund auf stderr). Das Protokoll für andere Sprachen: **eine Verbindung = eine Anfrage**, eine
UTF-8-Zeile mit `\n`, die Antwort ist eine Zeile (`OK …`, `ABBRUCH`, `FEHLER <Grund>`).

| Anfrage | Was passiert | Antwort |
|---|---|---|
| `OEFFNEN [Titel]` | Die Dateien-Seite geht auf; der Nutzer wählt eine Datei (Enter). Der Dateidienst kopiert sie nach `$HOME/Dokumente/<Name>` (eine gleichnamige alte Kopie wandert in deren `.Papierkorb`). Wählt er eine Datei aus den eigenen Dokumenten, wird nichts kopiert. | `OK <Pfad>` oder `ABBRUCH` |
| `SPEICHERN <Datei>[\t<Titel>]` | `<Datei>` ist ein Pfad relativ zu `Dokumente` und muss dort liegen. Der Nutzer öffnet den Zielordner und drückt F5. Gibt es das Ziel schon, bleibt die Auswahl offen (nie überschreiben). | `OK <Ort>/<Name>` oder `ABBRUCH` |
| `MELDEN <Titel>\t<Text>` | Meldung kurz in der Leiste (8 s, ohne Ton, höchstens eine je Sekunde und App) | `OK` |
| `RECHNEN_RECHNER`, `RECHNEN_STARTEN <json>`, `RECHNEN_STATUS [nr]`, `RECHNEN_ABHOLEN <nr>`, `RECHNEN_ABBRECHEN <nr>` (Mindestversion: Abschnitt 13) | Rechenarbeit an einen gekoppelten Saalburg-Rechner geben – nur mit `auslagern = ja` und eingeschaltetem Recht (Abschnitt 20) | `OK <json>`, `NICHT_VERFUEGBAR <Grund>` oder `FEHLER …` |
| `BESCHAEFTIGT an <Grund>` / `BESCHAEFTIGT aus` (ab Saalburg 202611301537) | „gerade nicht unterbrechen“ melden bzw. aufheben – nur mit `unterbrechung_sperren = ja`, nur für die App selbst; erneutes `an` verlängert (Abschnitt 8) | `OK bis HH:MM`, `OK` oder `FEHLER …` |
| `LINK_OEFFNEN <url>` (ab Saalburg 202612141952) | Einen Link im Browser von Saalburg öffnen (neuer Tab, Browser kommt nach vorn) – nur auf ausdrücklichen Wunsch des Nutzers in der App, nie automatisch beim Klick (Abschnitt 22). Nur `http://`/`https://` und nur eine Adresse, die der Nutzer in den letzten 2 Minuten in einer Webansicht dieser App geklickt hat (Abschnitt 22) – keine App öffnet so von sich aus Seiten | `OK` oder `FEHLER …` |
| `LINK <url>` (ab Saalburg 202612222018) | Eine Webadresse für den Nutzer: Die Leiste zeigt „<App>: <Adresse> · im Browser öffnen“ (30 s); erst ein Klick des Nutzers darauf öffnet sie als neuen Tab im Browser von Saalburg. Hat die App gerade die Tastatur, liegt die Adresse zusätzlich in der Zwischenablage. Nur `http://`/`https://` ohne Leer- und Steuerzeichen, höchstens 8000 Zeichen; zählt wie `MELDEN` (höchstens eine je Sekunde). Auch für Test-Apps auf dem Testplatz | `OK kopiert`, `OK` oder `FEHLER …` |
| `DRUCKEN <Name>` + Datei als Deskriptor (`SCM_RIGHTS`) | nur PDF, JPEG, PNG bis 100 MB, Recht `drucken`; der Nutzer bestätigt am Bildschirm (passt der Inhalt nicht zur Endung, gleich `FEHLER`, ohne Frage). Nimmt der Drucker das Format direkt an, geht die Datei unverändert hin; sonst wandelt Saalburg PDF und PNG in einem eingesperrten Prozess (ohne Netz, nur eigener Arbeitsordner, Zeit- und Speichergrenzen) in JPEG-Seiten um (300 dpi, höchstens 100 Seiten; ab Saalburg 202611241934, vorher Fehler). Geht die Umwandlung nicht, antwortet der Dienst mit `FEHLER`. | `OK`, `ABBRUCH` oder `FEHLER …` |

- **Warten**: Öffnen und Speichern antworten erst, wenn der Nutzer gewählt hat (auch nach
  Minuten). Die App sollte dabei ihre Ereignisschleife weiterlaufen lassen (Thread), sonst zeigt
  die Oberfläche „reagiert nicht“. Es ist immer nur eine Auswahl offen; eine zweite bekommt
  `FEHLER beschäftigt`.
- **Ton**: Meldungen sind stumm. Wer einen Ton will, spielt ihn selbst (Recht `ton`).
- **Drucken** braucht `drucken = ja` in `app.conf`; der Nutzer kann es in den Einstellungen
  (Spalte „Drucken“) abschalten, das gilt sofort. Einen Drucker richtet der Nutzer mit Claude
  ein (`drucken --drucker …`); fehlt er, antwortet der Dienst mit einem Fehler.
- **Test-Apps auf dem Testplatz** (ab Saalburg 202611241934): `MELDEN` und `DRUCKEN` (mit
  `drucken = ja`) gehen, `OEFFNEN`/`SPEICHERN` nicht (Abschnitt 15), `BESCHAEFTIGT` auch nicht.

### Zwischenablage, Ziehen und Ablegen

Beides läuft über das Wayland-Protokoll `wl_data_device` (Version 3, siehe 5):
- **Zwischenablage** zwischen Programmen: beliebige MIME-Typen, höchstens 8 je Quelle.
- **Mit Terminals**: Text, also `text/plain;charset=utf-8`, `text/plain`, `UTF8_STRING`.
- **Bildschirmfotos** des Nutzers (Druck-Taste) bietet die Ablage als `image/png` an, als Text
  den Pfad. Jedes neue Foto ist ein neues Angebot (`wl_data_device.selection`) an das Fenster
  mit Fokus, auch mehrere Fotos in derselben Sekunde (eigene Datei je Foto). Fragt eine App
  nach einem anderen Typ (z. B. `text/uri-list`, `text/html`), bekommt sie nichts (ab Saalburg
  202611241934; vorher den Pfad als Text).
- **Ziehen und Ablegen**: Text aus Terminals, und von Programmen `text/uri-list` bzw. Text;
  Dateien erscheinen als Pfade.

---

## 4. Sandbox

Jede installierte App läuft eingesperrt. Das lässt sich nicht abschalten.

- **`no_new_privs`**: setuid-Programme bringen keine Rechte.
- **seccomp**: Diese Systemaufrufe antworten mit `EPERM`, x32-Aufrufe ebenso:
  - Debuggen, Kernel, Start: `ptrace` (101), `acct` (163), `reboot` (169), `init_module` (175),
    `delete_module` (176), `finit_module` (313), `kexec_load` (246), `kexec_file_load` (320),
    `perf_event_open` (298), `bpf` (321), `userfaultfd` (323)
  - Einhängen und Dateisysteme: `pivot_root` (155), `mount` (165), `umount2` (166),
    `swapon` (167), `swapoff` (168), `open_tree` (428), `move_mount` (429), `fsopen` (430),
    `fsconfig` (431), `fsmount` (432), `fspick` (433)
  - Schlüssel und fremde Prozesse: `add_key` (248), `request_key` (249), `keyctl` (250),
    `name_to_handle_at` (303), `open_by_handle_at` (304), `process_vm_readv` (310),
    `process_vm_writev` (311)
  - `io_uring_setup`, `_enter`, `_register` (425–427)
  - Andere Architekturen als x86_64 beendet das System sofort.
- **Landlock** wie in Abschnitt 3, ab Kernel-ABI 6 zusätzlich: abstrakte Unix-Sockets und
  Signale nur innerhalb der eigenen App.
- **Netz**: Ohne Recht `netzwerk` bekommt die App einen eigenen Netz-Namensraum mit nur `lo`.
  Lokale Server auf 127.0.0.1 gehen also, nach außen nichts. Mit `netzwerk = ja` lebt sie im Netz
  des Systems und darf ab Saalburg 202612202033 **nicht lauschen**: Landlock lässt keinen TCP-Port
  binden (`EACCES`, außer Port 0), und Eingehendes aus dem Netz an ihre Sockets verwirft Saalburg
  (Abschnitt 7).
- **cgroup** `/sys/fs/cgroup/apps/<kennung>`:
  - `memory.max` = Speichergrenze der App (Standard 1024 MB, Web-Apps 2048 MB). Ab Saalburg
    202611270915 bringt die App dafür einen **Bereich** mit, den Wert wählt der Nutzer
    (Abschnitt „Speichergrenze“ unten); davor galt `ram_max` (16–16384 MB) fest;
  - `memory.high` 10 % darunter, höchstens 128 MB (z. B. 2048 → 1920 MB, ab Saalburg
    202611270915): Dort gibt der Kernel Seiten frei und bremst die App, statt sie an `memory.max`
    kreisen zu lassen. Bleibt sie dort mit hohem Speicherdruck hängen, beendet Saalburg sie
    (Abschnitt 8);
  - `pids.max` 512, Web-Apps 4096;
  - `memory.oom.group = 1`: Bei Speichermangel endet die ganze App, nicht einzelne Prozesse.
- **Geräte**: nur die aus Abschnitt 3. Kein Zugriff auf Tastatur oder Maus (`/dev/input`),
  **kein Mikrofon**; eine Kamera nur mit eingeschaltetem Recht `kamera` (unten).
- **Kamera** (ab Saalburg 202611302023): Der Kernel kennt USB-Kameras (UVC, `uvcvideo`) und
  eingebaute Laptop-Kameras über Video4Linux (V4L2). Eine App mit `kamera = ja` in der
  `app.conf` sieht das im Installationsdialog und im Store („Kamera: möglich, aus, bis du es in
  den Einstellungen einschaltest“); Zugriff hat sie erst, wenn der Nutzer in den Einstellungen →
  Apps & Rechte „Kamera“ einschaltet (oder `app einstellung <k> kamera ja` am Bildschirm
  bestätigt), und erst beim nächsten Start. Dann: Zusatzgruppe `kamera` und die Aufnahme-Knoten
  `/dev/video*` aus Abschnitt 3 – keine Media-Controller-Knoten, kein Mikrofon, keine anderen
  Geräte. Solange ein Prozess der App eine Kamera offen hat, zeigt die Leiste „Kamera an:
  <Name der App>“. Nur für installierte Apps; Test-Apps des Testplatzes bekommen die Kamera nie.
  Eine App prüft selbst, ob `/dev/video*` da und offen ist, und meldet sonst „keine Kamera“
  (Recht aus: `EACCES`; keine Kamera: kein Knoten). Ältere Systeme kennen `kamera` nicht und
  lehnen die app.conf ab: `saalburg = 202611302023` setzen.
- **Fremde Prozesse**: Andere Apps und claude laufen unter anderen UIDs und sind tabu.

### Speichergrenze (ab Saalburg 202611270915)

Die App nennt in der `app.conf` einen Bereich, den Wert legt der Nutzer fest:

| Angabe | Bedeutung | ohne Angabe |
|---|---|---|
| `ram_mindestens = 512M` | Untergrenze: darunter läuft die App nicht sinnvoll | ein Viertel der Empfehlung (mindestens 16 MB) |
| `ram_empfehlung = 2048M` | Vorgabe bei der Installation | Web-Apps 2048 MB, sonst 1024 MB |
| `ram_hoechstens = 8192M` | Obergrenze: mehr bringt der App nichts | keine (dann begrenzt nur der Rechner) |
| `ram_max = …` | älterer Name für `ram_empfehlung` (rückwärtsverträglich; nicht zusammen mit ihr) | |

Werte in MB (`512M`, `512`) oder GB (`4G`), 16 MB bis 64 GB, `ram_mindestens` ≤ `ram_empfehlung`
≤ `ram_hoechstens`. Ältere Systeme kennen die neuen Angaben nicht und lehnen die app.conf ab:
wer sie nutzt, setzt `saalburg = 202611270915`; `ram_max` allein geht überall.

- Der **Installations- und Update-Dialog** zeigt Wert und Bereich („2048 MB (wählbar 512 MB –
  12 GB in den Einstellungen)“).
- In den **Einstellungen** (Apps & Rechte) stellt der Nutzer den Wert mit einem Regler ein: von
  der Untergrenze bis zum kleineren von Obergrenze der App und RAM des Rechners minus Reserve
  fürs System (installiert max(1 GB, RAM/8), live vom Stick max(2 GB, RAM/4)). Liegt die
  Empfehlung darüber, bleibt sie wählbar. Daneben steht, wie viel die App höchstens belegt hat
  (`memory.peak`, auch frühere Starts).
- **Erhöhen** gilt sofort, auch für die laufende App (`memory.max` und `memory.high` werden
  gleich gesetzt); **Senken** unter den aktuellen Verbrauch gilt erst beim nächsten Start.
- Claude kann eine Änderung nur anfragen (`app einstellung <kennung> ram <MB>`); sie braucht die
  Bestätigung am Bildschirm.
- Die Summe aller Grenzen darf über dem RAM liegen: Grenzen sind keine Reservierung.
- Beendet Saalburg eine App an ihrer Grenze, bietet die Meldung „Grenze erhöhen“ an.

Eine App liest ihre aktuelle Grenze aus `/sys/fs/cgroup/apps/<kennung>/memory.max` und kann ihre
Caches danach richten (z. B. 70 % davon).

Der Nutzer kann jedes Recht in den Einstellungen abschalten (Netzwerk, GPU, Ton, Drucken,
Hintergrund, Aussehen) und die Steuerung durch Claude sowie virtuelle Maschinen (`kvm`), die
Kamera (`kamera`), Rechenaufträge an gekoppelte Rechner (`auslagern`, Abschnitt 20) und die
Webansicht (`webansicht`, Abschnitt 22) einschalten. Eine App muss damit leben, dass ein
Recht fehlt.

---

## 5. Grafik und Fenster

### Wayland

- **Socket**: `/run/wayland/wayland-0`, erreichbar über die Gruppe `wayland`.
- **Kein X11** und kein Xwayland.
- **Tastatur**: deutsche Belegung (xkb kommt vom Compositor), Wiederholung 30/s nach 500 ms.

| Schnittstelle | Version | Bemerkung |
|---|---|---|
| `wl_compositor` | 6 | |
| `wl_subcompositor` | 1 | |
| `wl_shm` | 1 | ARGB8888, XRGB8888 |
| `wl_seat` | 7 | Zeiger, Tastatur, Touch (`seat0`) |
| `wl_output` | 4 | Skalierung 1 |
| `xdg_wm_base` | 5 | Fenster und Popups, Ping/Pong |
| `zxdg_decoration_manager_v1` | 1 | Den Rahmen zeichnet die Oberfläche (serverseitig) |
| `wl_data_device_manager` | 3 | Zwischenablage, Ziehen und Ablegen |
| `zwp_linux_dmabuf_v1` | 4 | GPU-Puffer; Rückmeldung (`get_default_feedback`/`get_surface_feedback`) mit Render-Knoten als `main_device` und Formattabelle (ab 202611241046; vorher 3) |
| `wp_viewporter` | 1 | Ausschnitt und Zielgröße einer Fläche ² |
| `wp_fractional_scale_manager_v1` | 1 | bevorzugte Skalierung immer 120 (= 1,0) ² |
| `zwp_pointer_constraints_v1` | 1 | Zeiger sperren oder auf die Fläche begrenzen ² |
| `zwp_relative_pointer_manager_v1` | 1 | relative Mausbewegung (Spiele, 3D-Ansichten) ² |
| `wp_cursor_shape_manager_v1` | 1 | Zeigerformen ohne eigenes Bild ² |
| `zwp_idle_inhibit_manager_v1` | 1 | Bildschirm wach halten ² |
| `zxdg_exporter_v2`, `zxdg_importer_v2` | 1 | xdg-foreign: Elternfenster über Verbindungen hinweg (z. B. GTK-Dialog von Chromium) ³ |
| `zxdg_exporter_v1`, `zxdg_importer_v1` | 1 | dasselbe in Version 1 (GTK 3 importiert nur darüber); Griffe gelten für beide ³ |
| `saalburg_webansicht_manager_v1` | 1 | Webansicht für native Apps: eingesperrte HTML-Ansicht in einem Rechteck der eigenen Fläche (Abschnitt 22) ⁶ |

² ab Saalburg 202611230126 (Abschnitt 13). ³ ab Saalburg 202611241934. ⁴ ab Saalburg 202611261611. ⁵ ab Saalburg 202611302023. ⁶ ab Saalburg 202612141952.

Verhalten:
- **Fenster** bekommen per `configure` die Größe ihres Platzes und die Zustände „maximiert“
  und „an allen Rändern angelegt“, „aktiv“ nur mit Fokus. Ein Fenster, das die Größe nicht
  annimmt (z. B. JUCE-Programme unter Wine, die ihre Fenstergröße selbst führen), steht in
  seiner eigenen Größe oben links im Platz.
  Wer den Platz füllen will, übernimmt die Größe aus `configure`.
- **`wm_capabilities`**: Vollbild und Minimieren ². `set_fullscreen` gibt dem Fenster den ganzen
  Bildschirm (auch über der Leiste, Zustand `fullscreen`), solange es den Fokus hat; wechselt der
  Fokus, steht es wieder in seinem Platz, mit Fokus wieder im Vollbild, bis `unset_fullscreen`.
  `set_minimized` nimmt das Fenster vom Platz; es läuft weiter (und schläft nach 10 s, siehe 8)
  und steht in der Übersicht. Maximieren ist immer; ein Fenstermenü gibt es nicht.
- **Tastaturfokus**: Bekommt ein Fenster den Fokus, bevor es sein erstes Bild zeigt, meldet
  Saalburg ihn mit dem ersten Puffer noch einmal (`wl_keyboard.leave`, dann `enter`; ab Saalburg 202611231841). Eine App
  sollte beides jederzeit vertragen.
- **Dialoge** ³: Ein Fenster mit Elternfenster (`xdg_toplevel.set_parent` oder xdg-foreign
  `set_parent_of`) erscheint auf dem Platz seines Elternfensters und bekommt den Tastaturfokus;
  das Elternfenster wartet darunter und kommt zurück, wenn der Dialog zugeht. Holt der Nutzer
  das Elternfenster über die Übersicht zurück, steht dort wieder der Dialog; ein Klick ins
  Elternfenster (z. B. bei 1:1 auf dem anderen Platz) gibt dem Dialog den Fokus und erreicht
  die App nicht. Gilt nur innerhalb derselben App; xdg-foreign-Griffe sind zufällig.
- **Schwebende Dialoge** ⁴: Öffnet eine App über dieselbe Wayland-Verbindung ein weiteres
  Fenster mit Titel, aber ohne Elternfenster und ohne xdg-decoration (z. B. Meldungsfenster von
  Wine, das kein `set_parent` schickt), bekommt es keinen eigenen Platz: Es erhält ein
  `configure` ohne Größe (0×0) und ohne „maximiert“/„angelegt“, wählt seine Größe also selbst,
  und steht mittig über dem Fenster derselben Verbindung, innerhalb von dessen Platz, ohne
  Layoutwechsel und ohne eigene Kachel in der Übersicht. Der oberste schwebende Dialog hat die
  Tastatur, auch wenn der Nutzer ins Fenster darunter klickt (der Klick erreicht die App);
  geht er zu, bekommt das Fenster sie zurück. Windows-Taste+Q schließt ihn, `xdg_toplevel.move`
  verschiebt ihn. Einen eigenen Platz bekommt er doch, wenn sein erstes Bild größer als der
  Platz ist, er `set_maximized` schickt, sein Fenster zugeht oder er nachträglich ein
  Elternfenster meldet. Wer ein zweites Hauptfenster will, setzt eine xdg-decoration oder
  maximiert es; wer einen Dialog auf dem Platz des Elternfensters will, setzt `set_parent`.
- **Schattenfenster** ⁵: Ein weiteres Fenster derselben Verbindung ohne Titel (nie gesetzt
  oder leer), ohne Elternfenster und ohne xdg-decoration, das keine Eingaben nimmt (leere
  Eingaberegion) oder nach dem ersten Bild nur Rand ist (eine Seite höchstens 32 Pixel), gilt
  als Beiwerk des Fensters mit Titel – z. B. die vier Schattenfenster, die JUCE um sein
  Hauptfenster legt (unter Wine je ein eigenes `xdg_toplevel`). Es bekommt ein `configure`
  ohne Größe, aber keinen Platz, wird nicht gezeichnet, bekommt weder Tastatur noch Zeiger und
  steht nicht in der Übersicht. Fenster mit Titel bekommen ihren Platz vor Fenstern ohne; den
  Fokus hat beim Start das Hauptfenster, Windows-Taste+Q schließt es. Fenster ohne Titel, die
  Eingaben nehmen und größer sind, schweben wie oben.
- **Popups von Web-Apps** (ab Saalburg 202612170915): Weitere Fenster einer Web-App ohne
  Elternfenster (Chromium-Popups, auch mit xdg-decoration) schweben über dem App-Fenster, mit
  Rahmen und Kopfzeile der Oberfläche (Abschnitt 10). Native Apps betrifft das nicht.
- **Eingaberegion** ⁴: `wl_surface.set_input_region` gilt (auch für Unterflächen). Außerhalb
  der Region ist eine Fläche für den Zeiger durchlässig, die Fläche darunter bekommt ihn – z. B.
  Unterflächen mit leerer Region für OpenGL in Wine. Die undurchsichtige Region
  (`set_opaque_region`) wird nicht ausgewertet.
- **Ping/Pong**: Antwortet eine App 5 s lang nicht auf `xdg_wm_base.ping`, zeigt die Oberfläche
  „reagiert nicht“. Deshalb die Ereignisschleife nie lange blockieren.
- **Mauszeiger**: Eigene Zeiger über `wl_pointer.set_cursor` sind erlaubt. Mit
  `wp_cursor_shape` zeigt Saalburg eigene Bilder für Text, Hand (pointer), Kreuz, Bewegen und
  waagrechtes/senkrechtes Ändern; alle anderen Formen als normalen Pfeil.
- **Zeigersperre**: aktiv, solange der Zeiger über der Fläche steht (`locked`/`confined`).
  Gesperrt bleibt der Zeiger stehen, die App bekommt nur relative Bewegung. Regionen werden
  übergangen (gilt die ganze Fläche), `set_cursor_position_hint` ebenso. Die Windows-Taste
  löst jede Sperre sofort (einmalige Sperren enden damit, dauerhafte greifen erst wieder, wenn
  der Zeiger die Fläche verlassen und neu betreten hat).
- **Viewport und Skalierung**: Saalburg skaliert nicht (`wl_output` Skalierung 1, bevorzugt
  120/120). Der Viewport streckt Puffer auf die Zielgröße; Eingaben kommen in Koordinaten der
  Zielgröße.
- **Wach halten**: wird angenommen; Saalburg schaltet den Bildschirm bisher nie ab. Sichtbare
  Apps schlafen ohnehin nicht (siehe 8).

**Nicht vorhanden** (nicht darauf verlassen):
- Layer-Shell, xdg-activation;
- Text-Input bzw. Eingabemethoden (`zwp_text_input_v3`; Saalburg hat keine Eingabemethode,
  Text kommt über die Tastatur mit xkb), Primary Selection;
- Screencopy, Unterflächen-Synchronisation.

### GPU

- **Treiber**: Mesa 26 mit Iris für Intel (i915) über `/dev/dri`, nur mit Recht `gpu`
  (Web-Apps: Standard an).
- **Schnittstellen**: EGL und OpenGL ES (`mesa-egl`, `mesa-gles`), dazu GBM.
- **Vulkan**: Ein Vulkan-Treiber ist nicht installiert. Der Lader kommt nur als Abhängigkeit
  von Chromium mit.
- **Gerät finden**: Die Oberfläche nennt ihren Render-Knoten über linux-dmabuf Version 4
  (`main_device` der Rückmeldung); daran erkennt Mesa (EGL auf Wayland) die GPU, Apps müssen
  nichts tun. Vor Saalburg 202611241046 fehlte diese Angabe: native Apps mit `gpu = ja` (EGL über
  `wl_display`) fanden kein Gerät und zeichneten per Software (im Protokoll
  „libEGL warning: failed to get driver name for fd -1“). Web-Apps waren nicht betroffen.
  Wer EGL direkt auf GBM oder `EGL_PLATFORM_DEVICE` nutzt, öffnet `/dev/dri/renderD128`.
- **Nur Render-Knoten**: zeichnen und rechnen ja, Anzeige (`card*`, KMS, Modus) nie.
- **Ohne Recht `gpu`**: Programme zeichnen per Software in `wl_shm`-Puffer.
- **Videodekodierung (VA-API, ab Saalburg 202611272346)**: `libva` mit den Treibern
  `radeonsi_drv_video.so` (Mesa, AMD) und `iHD_drv_video.so` (intel-media-driver, Intel ab
  Broadwell, z. B. N100) unter `/usr/lib/dri`, dazu `vainfo`. Native Apps mit `gpu = ja` können
  VA-API über den Render-Knoten nutzen (libva wählt den Treiber selbst). In QEMU und auf Rechnern
  ohne passenden Treiber schlägt `vaInitialize` fehl; dann per Software dekodieren.

### Aussehen für native Apps (ab Saalburg 202611240808)

Native Apps (`art = programm`, eigene Fenster) zeichnen selbst. Damit sie wie Saalburg aussehen,
legt Saalburg Farben, Schriften und Maße in eine einfache Datei. Sie kommt aus derselben Quelle
wie die Farben der Oberfläche und `saalburg.css` der Web-Apps, die drei können nicht
auseinanderlaufen.

| Pfad | Inhalt |
|---|---|
| `/daten/system/aussehen/saalburg.conf` | **zuerst lesen**: aktuelle Werte mit Schrift und Schriftgröße aus den Einstellungen; von der Oberfläche geschrieben, für jede App lesbar (Landlock) |
| `/usr/lib/osproto/aussehen/saalburg.conf` | Vorgaben ab Werk im selben Format, falls die erste Datei fehlt |

**Format**: UTF-8, eine Angabe je Zeile `schluessel = wert`, `#` leitet Kommentarzeilen ein.
Unbekannte Schlüssel überspringen (neue Rollen kommen ohne neue Formatnummer dazu). Beispiel
(Schriftgröße 32, Vorgabe):

```
format = 1
farbschema = dunkel
schrift_fest = Terminess Nerd Font Mono
schrift_fest_datei = /usr/share/fonts/saalburg/Terminess-Regular.ttf
schrift_fest_fett_datei = /usr/share/fonts/saalburg/Terminess-Bold.ttf
schrift_text = DejaVu Sans
schrift_text_datei = /usr/share/fonts/dejavu/DejaVuSans.ttf
schrift_text_fett_datei = /usr/share/fonts/dejavu/DejaVuSans-Bold.ttf
zeilenhoehe = 32
skalierung = 1.14
abstand = 8
rundung = 10
grund = #111218
karte = #1a1b26
…
```

| Schlüssel | Bedeutung |
|---|---|
| `format` | Formatnummer, derzeit `1`. Ändert sich nur, wenn sich die Bedeutung vorhandener Schlüssel ändert |
| `farbschema` | `dunkel` (derzeit immer) |
| `schrift_fest`, `schrift_text` | Familienname der festen Schrift (Code, Tabellenraster, Terminal) bzw. der Fließtext-Schrift, wie der Nutzer sie gewählt hat; dieselben Namen liefert fontconfig für `monospace` bzw. `sans-serif` |
| `schrift_…_datei`, `schrift_…_fett_datei` | TTF-Dateien dazu (normal, fett) für FreeType, ohne fontconfig |
| `zeilenhoehe` | Schriftgröße der Oberfläche als Zeilenhöhe in Pixeln (20, 24, 28, 32). Die Oberfläche wählt die Pixelgröße der Schrift so, dass Ober- plus Unterlänge genau eine Zeile füllen |
| `skalierung` | `zeilenhoehe / 28`, zwei Nachkommastellen (28 px = 1.00, 32 px = 1.14), wie der Seitenzoom der Web-Apps. Feste Pixelmaße der App damit malnehmen |
| `abstand` | Abstand-Grundmaß in Pixeln, schon skaliert (7 bei 100 %); Ränder und Lücken als Vielfache |
| `rundung` | Eckenradius von Karten und Knöpfen in Pixeln, schon skaliert (9 bei 100 %) |

**Farbrollen** (`#rrggbb`, deckend):

| Rolle | Bedeutung | Vorgabe |
|---|---|---|
| `grund` | Hintergrund des Fensters | `#111218` |
| `seite` | Seitenleisten, dunkler als der Grund | `#0b0c11` |
| `karte` | Flächen: Karten, Eingabefelder, Werkzeugleisten | `#1a1b26` |
| `flaeche_hoch` | hervorgehobene Fläche: unter dem Zeiger, gewählt, Menüs | `#24283b` |
| `rahmen` | Trennlinien, Ränder | `#2a2e42` |
| `text` | Text | `#c0caf5` |
| `text_hell` | betonter Text, Überschriften | `#f2f4fb` |
| `text_gedaempft` | leiser Text, Hinweise, Tastenkürzel | `#8089b0` |
| `text_aus` | deaktiviert | `#565f89` |
| `akzent` | Fokus, Links, Hauptknopf, Fortschritt | `#7aa2f7` |
| `akzent_hell` | Akzent unter dem Zeiger | `#9db8fa` |
| `akzent_flaeche` | große Akzentflächen (Titel, Symbol), Saalburg-Blau | `#3d59a1` |
| `akzent_text` | Text auf `akzent` (Hauptknopf, Fokuszeile) | `#0c0d13` |
| `auswahl` | markierter Text, gewählte Zeile (Hintergrund) | `#364466` |
| `erfolg`, `warnung`, `fehler` | Erfolg, Warnung/Rückfrage, Fehler/Löschen | `#9ece6a`, `#e0af68`, `#f7768e` |
| `info` | Hinweis, läuft gerade | `#7dcfff` |
| `terminal_grund`, `terminal_text` | Standardfarben im Terminal (Terminal-Apps: dort nichts übermalen) | `#1a1b26`, `#c0caf5` |

Dieselben Farben haben Web-Apps unter `--saalburg-…` (Abschnitt 10): `grund` = `--saalburg-grund`,
`karte` = `--saalburg-karte`, `flaeche_hoch` = `--saalburg-karte-hell`, `rahmen` =
`--saalburg-linie`, `text_gedaempft` = `--saalburg-leise`, `erfolg`/`warnung` = `--saalburg-gut`/`-warn` usw.

**Regeln**
- **Aus Saalburg kommen**: Grundflächen (`grund`, `seite`, `karte`, `flaeche_hoch`), Text,
  Rahmen, Akzent und Auswahl, Meldungsfarben, die Schriften der Bedienelemente und die Größe
  (`zeilenhoehe`/`skalierung`). Keine eigene Hintergrundfarbe fürs Fenster, kein eigenes
  Farbschema, keine eigene Schriftgröße.
- **Eigene Farben erlaubt** für Inhalte: Dokument- und Seitenfarben (Stilus), Zellen- und
  Diagrammfarben (Tabula), Spielgrafik, Bilder, Syntaxfarben, Farben, die der Nutzer selbst
  wählt. Ebenso eigene Schriften für erzeugten Inhalt (z. B. Dokumentschriften).
- **Spiele**: Menüs, Dialoge und Rahmen um das Spielfeld nach Saalburg; die Spielgrafik bleibt.
- Die `farbe` in `app.conf` ist nur die Kachelfarbe der Übersicht, kein Aussehen der App.

**Ausweichwerte**: Fehlt `/daten/system/aussehen/saalburg.conf` (älteres Saalburg, noch nicht
geschrieben), die Vorgaben aus `/usr/lib/osproto/…` lesen; fehlt auch die oder ein Schlüssel,
die Vorgaben aus den Tabellen oben verwenden. Eine App muss ohne beide Dateien laufen.

**Änderungen**: Die Oberfläche schreibt die Datei beim Start und bei jeder Änderung von Schrift
oder Schriftgröße neu, immer als neue Datei (`saalburg.conf.neu`, dann `rename`): Eine App sieht
nie eine halbe Datei. Mindestens beim nächsten Start der App gilt der neue Stand. Wer laufend
mitgehen will, beobachtet den **Ordner** `/daten/system/aussehen` mit inotify (`IN_MOVED_TO`,
Name `saalburg.conf`; nicht die Datei selbst, sie wird ersetzt), liest neu und zeichnet neu.
Die Farben ändern sich nur mit einem System-Update.

**Baustein zum Einlesen**: `beispiele/saalburg_aussehen.zig` in diesem Repo (Zig 0.16, nur
Systemaufrufe, mit Test): Laufzeit-Datei, Vorgaben, Ausweichwerte, inotify. Kurzform:

```zig
const aussehen = @import("saalburg_aussehen.zig");

var a = aussehen.laden();                    // a.farben.grund, a.zeilenhoehe, a.schrift_text_datei.t() …
const beobachter = aussehen.beobachten();    // ?i32, mit poll() in die Ereignisschleife
// bei POLLIN: if (aussehen.geaendert(fd)) { a = aussehen.laden(); neu_zeichnen(); }
```

Terminal-Apps (`art = terminal`) lesen dieselbe Datei. Sie lassen den Standardhintergrund des
Terminals stehen (`terminal_grund`) und setzen Text-, Akzent- und Meldungsfarben als 24-Bit-Farben
(`ESC[38;2;r;g;bm`).

---

## 6. Ton

- **ALSA direkt**, ohne Tondienst: kein PulseAudio, kein PipeWire-Dienst, keine JACK-Brücke.
  Die PipeWire-Bibliotheken liegen nur für Chromium bei.
- **Recht `ton`** (Web-Apps: Standard an) gibt die Gruppe `audio` und Zugriff auf `/dev/snd`.
- **Gerät `default`**: Mischt per `dmix`, alle Apps spielen gleichzeitig – immer an dieselbe
  Stelle (ab Saalburg 202612012354): Eine Ton-Weiche des Systems leitet von dort in die
  gewählte Ausgabe (Bluetooth-Kopfhörer, analog, HDMI, USB). Wechselt die Ausgabe (der Nutzer
  wählt mit `ton ausgabe …` oder in Einstellungen → Ton, ein Kopfhörer verbindet oder trennt
  sich, USB-Lautsprecher kommen oder gehen), spielt eine laufende App ohne Neustart sofort über
  die neue – nach einem kurzen Übergang. Deshalb immer `default` öffnen, **nie** `hw:X,Y`: die
  Soundkarten gehören der Weiche.
- **Verzögerung** (ab Saalburg 202612012354): `snd_pcm_delay` auf `default` enthält auch die
  Verzögerung hinter der Weiche – Weiche, Ausgabe und bei Bluetooth Puffer, Codec und
  Kopfhörer (typisch 150–250 ms, am Kabel wenige Millisekunden). Wer Bild und Ton abgleicht
  (Video, Spiele, Musik zu Bild), nimmt `snd_pcm_delay`; Chromium und damit Web-Apps tun das
  von selbst (`AudioContext.outputLatency` enthält den Wert). Der Wert ändert sich beim
  Wechsel der Ausgabe – je Abgleich neu abfragen, nicht einmal beim Start merken.
- **Stoppen** (ab Saalburg 202612020824): Bricht eine App ab (`snd_pcm_drop`, `snd_pcm_close`
  ohne `snd_pcm_drain`) oder liefert sie keinen Ton mehr (Pause), und spielt keine andere App,
  verwirft das System den Ton, der hinter `default` noch unterwegs ist – auch im
  Bluetooth-Weg; danach läuft nur noch der Puffer im Kopfhörer selbst nach. Wer den Rest
  hören will (Ende eines Klangs), ruft `snd_pcm_drain`. Dafür meldet das Standardgerät dem
  System über einen Socket, bis wann die App Ton geliefert hat; die App muss nichts tun.
- **Bluetooth-Kopfhörer** (ab Saalburg 202612011939): Ist ein Kopfhörer verbunden, ist er die
  Ausgabe „bluetooth“ (bei `auto` vor allen anderen). Für die App ändert sich nichts: sie spielt
  wie immer über `default`, das System leitet den Ton weiter (A2DP, nur Wiedergabe). Eine App
  bekommt keinen Zugang zu Bluetooth selbst (kein D-Bus, kein Koppeln). Die Loopback-Karte in
  der Geräteliste (bis Saalburg 202612011939 „Bluetooth“, ab 202612012354 „Weiche“) ist Teil
  dieses Wegs und nicht zum direkten Öffnen gedacht.
- **Programme mit eigener glibc** (ab Saalburg 202612222018): Bringt eine App ihre glibc samt
  alsa-lib (`libasound.so.2`) selbst mit – etwa ein eigenes Chromium für glibc oder Wine-Programme
  –, öffnet auch sie einfach `default`: Saalburgs Standardgerät liegt als libc-unabhängiges Modul
  im System und wird über `/etc/asound.conf` mit festem Pfad geladen; die alsa-lib der App liest
  diese Datei wie die des Systems. Verzögerung und Stoppen (oben) gelten genauso. Die App braucht
  dafür nur das Recht `ton`; nichts muss in ihr Paket, kein eigenes `~/.asoundrc`, kein
  `ALSA_CONFIG_PATH`. Die alsa-lib der App muss `/usr/share/alsa/alsa.conf` als Konfiguration
  nehmen (Vorgabe fast aller Distributionen). Davor kannte eine glibc-alsa-lib das Gerät nicht
  („Unknown PCM saalburg“); als Behelf ging ein `~/.asoundrc` mit
  `pcm.!default { type plug slave.pcm "saalburg_laut" }` – ohne Verzögerung hinter der Weiche und
  ohne Stopp-Signal. Wer ältere Systeme unterstützt, behält den Behelf nur dort
  (`saalburg_laut` ist ein interner Name und kann sich ändern).
- **Lautstärke** regelt das System (Regler „Saalburg“, Tasten der Tastatur). Eine App sollte
  keine Hardware-Regler stellen.
- **Aufnahme ist für alle gesperrt**, auch für Claude.
- **Neue Geräte**: Steckt der Nutzer im Betrieb USB-Lautsprecher ein oder verbindet einen
  Bluetooth-Kopfhörer, wählt Saalburg die Ausgabe neu; schon laufende Apps spielen bis zu
  ihrem Neustart über die bisherige Ausgabe. Eine App sollte ihr PCM-Gerät nach einem Fehler neu öffnen, statt abzubrechen.
- **Wach durch Ton**: Eine App, die gerade Ton abspielt, wird nicht eingefroren (siehe 8).

---

## 7. Netz

- Nur mit Recht `netzwerk` (Web-Apps: Standard an), sonst nur `lo`.
- **DNS**: `/etc/resolv.conf` zeigt auf `/run/netz/resolv.conf`. Die Datei kann sich im
  Betrieb ändern (Netzwechsel, Schalter), deshalb nicht dauerhaft zwischenspeichern.
- **Schutz vor Schadseiten** (ab Saalburg 202611241046, Standard an, nur der Nutzer schaltet ihn
  ab): Saalburg fragt Quad9 (9.9.9.9, 149.112.112.112, mit IPv6 auch 2620:fe::fe/::9), das
  bekannte Schad- und Betrugsseiten nicht auflöst (NXDOMAIN). Sperrt ein Netz Quad9, gelten
  die DNS-Server des Netzes. Folgen für Apps: Namen aus dem lokalen Netz (`fritz.box`,
  Rechnernamen ohne Punkt, `.local`) lösen in der Regel nicht auf – Geräte im LAN über ihre
  IP-Adresse ansprechen (wie bei `netz_ziele`); Netzlaufwerke mit Rechnernamen löst Saalburg
  selbst auf (Abschnitt 16). Zustand lesbar in `/run/netz/schutz`
  (`zustand aktiv|rueckfall|aus|wartet`), nur zur Anzeige.
- **TLS**: Die Wurzelzertifikate liegen in `/etc/ssl/certs/ca-certificates.crt`
  (Paket ca-certificates).
- **`netzwerk = ja` heißt nur ausgehend** (ab Saalburg 202612202033): Die App läuft im Netz des
  Systems, verbindet sich frei (TCP, UDP, IPv4, IPv6, auch an Server auf `127.0.0.1`/`::1` des
  Rechners), und Antworten auf ihre eigenen Verbindungen kommen an (DNS, QUIC, STUN …). Lauschen
  geht nicht:
  - `bind` an einen festen TCP-Port – an jeder Adresse, auch `127.0.0.1`, und an jedem Port, auch
    über 1024 – scheitert mit `EACCES`. `bind` an Port 0 (zufälliger Port, z. B. vor `connect`)
    geht.
  - Neue eingehende Verbindungen und Datagramme aus dem Netz an Sockets der App verwirft Saalburg –
    IPv4 und IPv6, TCP und UDP, gleich ob der Port fest (UDP) oder zufällig ist. Nur vom Rechner
    selbst über `lo` kommt etwas an.
  - Antworten von einer anderen Adresse als der angesprochenen kommen nicht an – z. B. auf einen
    UDP-Broadcast im LAN. Für die Geräte-Suche im LAN `netz_ziele` mit `broadcast` nehmen
    (Abschnitt 16). Kein mDNS oder Avahi, kein Multicast-Empfang.
  - Die Ports des Systems (8443, 47800, 47801) vergibt der Kernel nie als zufälligen Port.

  Wer Verbindungen annehmen soll (z. B. ein Messgerät, das per MQTT sendet), nimmt statt
  `netzwerk = ja` die Angabe `netz_eingang` (nur aus dem Heimnetz) und für wenige Dienste im
  Internet `netz_internet` (ab Saalburg 202612191946, Abschnitt 16). Vor Saalburg 202612202033
  konnte eine App mit `netzwerk = ja` auf Ports über 1024 lauschen, auch über IPv6; eine solche
  App startet danach weiter, ihr `bind` scheitert aber.
- **Begrenztes Netz**: Ohne `netzwerk = ja` kann eine App einzelne LAN-Ziele bekommen
  (`netz_ziele`, `netzwerk = lan:<adresse>:<port>`); sie erreicht dann nur diese – per TCP,
  mit `netz_ziele = name:udp…` auch per UDP, mit `…+broadcast` zusätzlich UDP-Broadcast ins
  Subnetz des Ziels (ab Saalburg 202611301537, Abschnitt 16).
- **Kabel und WLAN** (ab Saalburg 202612011732): Saalburg verbindet sich per Kabel oder WLAN; ist
  beides da, geht das Kabel vor. Eingerichtet wird nur vom Nutzer am Bildschirm
  (Einstellungen → Netzwerk) – Apps haben darauf keinen Einfluss und sehen keine WLAN-Kennwörter.
  Ein Kabel kann eine **feste Adresse nur für einzelne Ziele** haben (z. B. direkt zu einer
  Maschinensteuerung, ohne Gateway): dann geht nur der Verkehr zu diesen Zielen über das Kabel,
  alles andere (Internet) über das WLAN – auch wenn beide im selben Subnetz liegen. Für Apps
  ändert sich nichts: Netzziele erreichen sie wie bisher über die eingetragene Adresse.
- **Apps mit `kvm = ja`** (ab Saalburg 202611260908): Mit Netzrecht nur Internet und DNS, nie das LAN
  und nie das System selbst (eigener Netz-Namensraum mit Sperre, kein IPv6); LAN-Ziele gibt es
  für sie nicht (Abschnitt 17).

---

## 8. Lebenszyklus

| Ereignis | Was passiert | Was die App tun sollte |
|---|---|---|
| Start | Ladeanzeige („startet …“) bis zum ersten Fenster. Ab Saalburg 202612222018: kommt nach 20 s kein Fenster und ist die App eingefroren oder rechnet seit 8 s nicht, steht dort „reagiert nicht · hier klicken: neu starten“ (Leiste: „App neu starten“); solange sie rechnet, bleibt es bei „startet …“. Ab Saalburg 202612240615: Endet die App, ohne ein Fenster gezeigt zu haben, steht nach 2 s „hat sich beendet, ohne ein Fenster zu zeigen · hier klicken: neu starten“ auf dem Platz, bis der Nutzer etwas tut (davor wurde er nach 60 s leer). Beendet sich die vorige Instanz noch, wartet der neue Start auf ihr Ende | schnell ein erstes Fenster zeigen; lange Vorbereitung (z. B. beim ersten Start) rechnend erledigen oder früh ein Fenster mit Fortschritt zeigen |
| Unsichtbar seit 10 s | `cgroup.freeze`: keine Rechenzeit, Speicher bleibt | Zeitgeber und Netzverbindungen müssen ein Einfrieren überstehen |
| Unsichtbar seit 2 min oder Speicher knapp | Speicher wird ausgelagert (`memory.reclaim`, verschlüsselte Auslagerung auf der SSD) | nichts, die Seiten kommen bei Bedarf zurück |
| Wieder sichtbar | sofort aufgetaut. Ab Saalburg 202612222018: Wählt der Nutzer in der Übersicht den **App-Eintrag** einer App, die schon ein Fenster hat, das nicht zu sehen ist, kommt dieses Fenster zurück – es startet keine zweite Instanz. Jeder neue Prozess der App (Start, Link an den Browser) wird erst nach dem Auftauen gestartet | nach dem Auftauen zügig auf den Ping (`xdg_wm_base.ping`) antworten und neu zeichnen; wer 10 s nicht antwortet, bekommt in der Leiste „App neu starten“ (beendet nach einem Klick des Nutzers alle Prozesse der App hart, dann Neustart; nie angeboten, solange die App „nicht unterbrechen“ meldet) |
| Fenster schließen (Windows-Taste+Q, Entf in der Übersicht) | `xdg_toplevel.close` bzw. `SIGHUP` beim Terminal; Windows-Taste+Q bittet nur. Bei Entf: reagiert die App nach 3 s nicht, endet ihre cgroup hart (`cgroup.kill`); mit `schliessen_frist` ⁴ erst nach der Frist `SIGTERM`, 3 s später hart. Ein Dienst (`dienst`) läuft weiter. Ab Saalburg 202612240615: Der eigene MCP-Server zählt dabei nicht als laufende App; nach Entf bekommt auch er `SIGTERM` (nach 3 s hart) und darf sich für Claude danach neu starten. Öffnet der Nutzer die App gleich wieder, während ihr Fenster noch nachfragt, kommt nach 3 s dieses Fenster zurück | `close` beachten, Stand speichern, beenden |
| Entfernen (Store-Seite³ oder `app entfernen`) | Der Nutzer wählt „Daten behalten“ (Standard) oder „Auch Daten löschen“. Läuft die App, wird sie vorher wie beim Schließen beendet (erst freundlich, nach 3 s hart); nach der Bestätigung am Bildschirm wird `/daten/apps/<kennung>` gelöscht, `$HOME` bleibt bzw. wird mit gelöscht | Daten so in `$HOME` ablegen, dass eine Neuinstallation sie wieder nutzen kann (Version mitspeichern, ältere Stände lesen können) |
| Update der App (Store, Claude, `app installieren`, `app zurueck`; ab Saalburg 202612202249) | Läuft die App, enden ihre Fenster (erst freundlich; nach `schliessen_frist` ⁴ – ab 202612211731 ohne Angabe 10 s, davor 3 s hart – `SIGTERM`, 3 s später hart), der Dienst ebenso; dann startet der Dienst der neuen Fassung, danach öffnet das Fenster mit der neuen Fassung auf demselben Platz. Ausnahmen unten (Update ohne Rückfrage, „nicht unterbrechen“, Web-Apps) | Stand so in `$HOME` halten, dass die neue Fassung ihn übernimmt (alte Formate lesen können); auf `close`/`SIGTERM` speichern |
| Ausschalten oder Neustart | `SIGTERM`, bis zu **12 s** Frist, danach hart. Mit `schliessen_frist` ⁴: zuerst `xdg_toplevel.close` an alle Fenster der App (unter Wine `WM_CLOSE`), `SIGTERM` erst nach der Frist; Saalburg wartet entsprechend länger | auf `SIGTERM` (bzw. `close`) speichern und enden |
| Nach dem Neustart | Saalburg öffnet die App wieder auf ihrem Platz (Web-Apps mit der letzten Seite derselben Herkunft) | Stand beim Start wiederherstellen |
| Die App meldet „nicht unterbrechen“ (`unterbrechung_sperren = ja`, ab Saalburg 202611301537) | Kein Einfrieren und Auslagern, kein Ende durch den Speicherwächter, keine System-Updates und Neustarts; Ausschalten nur nach Rückfrage (unten) | nur so lange melden, wie eine Unterbrechung wirklich schadet |
| Speichermangel | Der Kernel beendet zuerst schlafende Apps (oom_score_adj 800), dann wache (300), dann Claude (-500); Dienste haben -900 | regelmäßig speichern |
| An der eigenen Speichergrenze festgefahren: über `memory.high`, Speicherdruck (PSI über 10 %) oder ständiges Nachladen eben verdrängter Seiten (über 20 MB/s), etwa 10 s lang (ab Saalburg 202611270915) | Saalburg beendet die App: `SIGTERM` an alle Prozesse, nach 3 s hart (`cgroup.kill`); die Leiste meldet „… beendet: Speichergrenze … · neu starten · Grenze erhöhen“, die Einstellungen halten es fest („Zu erledigen“). Ebenso gemeldet, wenn der Kernel sie an `memory.max` beendet (OOM) | unter der Grenze bleiben (Caches und Puffer nach `memory.max` richten), auf `SIGTERM` speichern; einen passenden Bereich (`ram_mindestens`/`ram_empfehlung`/`ram_hoechstens`) angeben |

³ Knopf „Entfernen“ auf der Store-Seite ab Saalburg 202611230257 (Abschnitt 13); in der Übersicht öffnet
Strg+I die Store-Seite der markierten App. Mitgelieferte Apps haben keinen Knopf.
⁴ ab Saalburg 202611261611.

**Update einer laufenden App** (ab Saalburg 202612202249): Nach einem Update läuft keine alte
Fassung neben der neuen weiter – auch nicht ein Fenster, das Saalburg nach einem Neustart aus der
Sitzung wieder geöffnet hat. Vorher lief ein offenes Fenster mit der alten Fassung weiter, bis man es
schloss.

- Fenster und Dienst der alten Fassung werden beendet (wie beim Entfernen, siehe Tabelle). Der
  Dienst der neuen Fassung startet erst, wenn kein Prozess der alten mehr läuft – ein Port aus
  `netz_eingang` ist dann frei. Danach öffnet das Fenster mit der neuen Fassung auf seinem Platz;
  war es nicht zu sehen, ohne den Fokus zu nehmen. Fenster ohne Platz (nur in der Übersicht)
  öffnen ab 202612211731 wieder nur in der Übersicht, ohne Platz und ohne Fokus; davor wurden sie
  beendet, aber nicht wieder geöffnet.
- **Ungespeicherte Arbeit**: Die App bekommt `close` (Wine: `WM_CLOSE`) und Zeit zum Speichern:
  ab 202612211731 die `schliessen_frist`, ohne Angabe **10 s**; danach `SIGTERM`, 3 s später das
  harte Ende. Davor galt dasselbe wie beim Entfernen (ohne `schliessen_frist` nach 3 s hart), und
  das Entfernen bleibt so. Wer beim Schließen nachfragt („Änderungen speichern?“), braucht
  `schliessen_frist` – besser: laufend speichern und sich ohne Rückfrage beenden können.
- **Update ohne Rückfrage** (Claude allein, Abschnitt 12): Ist die App zu sehen oder hat sie den
  Fokus, wird der Wechsel aufgeschoben, bis der Nutzer sie schließt, sie 10 s nicht zu sehen ist
  oder er in der Leiste „Update … bereit · neu starten“ klickt. Bis dahin laufen Fenster **und**
  Dienst mit der alten Fassung – nie gemischt. Hat der Nutzer das Update bestätigt (Dialog,
  „Aktualisieren“ im Store), wechselt Saalburg sofort.
- **„Nicht unterbrechen“**: Solange die App es meldet, wartet der Wechsel; danach gilt er wie ein
  Update ohne Rückfrage.
- **Web-Apps**: Chromium startet nur neu, wenn sich etwas geändert hat, das beim Start gilt (Adresse,
  Rechte, `aussehen.css`/`.js`, alle übrigen Angaben außer `version`, `name`, `beschreibung`,
  `symbol`, `farbe`, `reihe`, `kategorie`, `saalburg`; `claude_hinweise.txt` zählt nicht). Sonst
  läuft die App einfach weiter.
- Ein MCP-Server der alten Fassung, auch ohne Fenster, endet ab Saalburg 202612240615 mit dem Wechsel
  (`SIGTERM`, nach 3 s hart); Claude verbindet sich mit der neuen neu. Davor blieb er bis zum Ende
  seiner Verbindung bei der alten Fassung. Test-Apps auf dem Testplatz sind nicht betroffen.

**Schließ-Frist** (`schliessen_frist = <Sekunden>`, 1–120, ab Saalburg 202611261611): für Apps,
die beim Beenden aufräumen müssen und `SIGTERM` nicht als Bitte verstehen – z. B. Windows-
Programme unter Wine, die bei `SIGTERM` sofort enden, ohne `WM_CLOSE` zu verarbeiten. Ohne die
Angabe bleibt alles wie oben. Die Frist gilt für Entf in der Übersicht, Entfernen, Updates (ab
Saalburg 202612202249) und Ausschalten; Windows-Taste+Q beendet ohnehin nie hart. Fragt die App beim Schließen nach (z. B.
„Änderungen speichern?“), sieht der Nutzer das beim Ausschalten nicht – nach der Frist kommt
`SIGTERM`. Eine App sollte sich also auch ohne Rückfrage sauber beenden können.

### App-Dienst (`dienst`, ab Saalburg 202612191946)

Für Apps, die arbeiten müssen, während ihr Fenster zu ist oder kein Platz frei ist – etwa ein
Mitschneider, der Messwerte annimmt und speichert. Der Dienst ist ein zweiter Prozess der App
ohne Fenster:

- **app.conf**: `dienst = exec /daten/apps/<kennung>/aktuell/<programm> dienst` (höchstens 255
  Zeichen). Nur bei `art = terminal` oder `programm`, nicht zusammen mit `laeufer`, Kennung
  höchstens 24 Zeichen. Im Installationsdialog: „Läuft dauerhaft im Hintergrund“; bei einem
  Update, das ihn neu bringt, ist das ein neues Recht.
- **Wann er läuft**: ab der Installation und bei jedem Hochfahren, ohne dass jemand die App
  öffnet; er wird nie eingefroren oder ausgelagert. Endet er von selbst, startet Saalburg ihn
  neu (nach 2 s, 4 s, … höchstens 5 min; nach 10 min ohne Absturz wieder von vorn). Der Nutzer
  kann ihn in den Einstellungen (Apps & Rechte, Liste „Dienste“ mit Zustand, Speicher und CPU)
  anhalten; das gilt, bis er ihn wieder startet, auch über einen Neustart.
- **Rechte und Daten**: dieselbe Kennung, dasselbe `$HOME`, derselbe `$XDG_RUNTIME_DIR`, dasselbe
  Netz und dieselben Rechte wie das Fenster – nicht mehr. Dazu `SAALBURG_APP_DIENST=1`. Er soll
  kein Fenster öffnen. Speichergrenze wie die App (Abschnitt 4), für den Dienst getrennt gezählt;
  an ihr gilt der Speicherwächter wie für eine wache App. Ausgaben landen in `$HOME/dienst.log`
  (beim Start ab 1 MB nach `dienst.log.1` verschoben).
- **Fenster und Dienst** sprechen über einen eigenen Unix-Socket im Datenordner (`$HOME/…`), nicht
  über `/tmp` und nicht über abstrakte Sockets (Saalburg trennt sie je Prozess-Start). Das Fenster
  muss damit leben, dass der Dienst gerade neu startet oder angehalten ist.
- **Claude und Fernzugriff** erreichen den Dienst, auch wenn das Fenster zu ist: Hat eine App einen
  Dienst, lauscht **der Dienst** auf `$SAALBURG_APP_SOCKET` (Kanal zum MCP-Server, Abschnitt 9) und
  `$SAALBURG_FERN_SOCKET` (Abschnitt 16); das Fenster nicht. Saalburg startet dafür kein Fenster.
- **Beenden**: Anhalten, Update (die neue Fassung startet danach mit ihren Rechten; nicht,
  solange die App „nicht unterbrechen“ meldet; ab Saalburg 202612202249 erst, wenn kein Fenster der
  alten Fassung mehr läuft, und bei einem aufgeschobenen Update ohne Rückfrage zusammen mit dem
  Fenster, siehe „Update einer laufenden App“), Entfernen und Ausschalten schicken `SIGTERM` an
  alle Prozesse des Dienstes; nach der Frist (`schliessen_frist`, sonst 10 s) endet er hart.
  Auf `SIGTERM` speichern und enden.
- **Sperren**: Meldet die App „nicht unterbrechen“ (unten), gilt das auch für ihren Dienst (kein
  Ende durch den Speicherwächter, Vorrang beim Kernel); der Dienst darf es selbst melden
  (`BESCHAEFTIGT`, Abschnitt 3 – er spricht als die App).
- Auf dem Testplatz gibt es keine Dienste.

**Wach bleiben** Apps, wenn:
- ein Platz sie zeigt;
- sie Ton abspielen;
- Claude mit ihnen verbunden ist;
- sie `hintergrund = ja` haben. Das ist der Standard aus der app.conf, der Nutzer kann es
  abschalten. Nur verwenden, wenn die App unsichtbar wirklich weiterarbeiten muss, z. B. bei
  langen Rechnungen oder Synchronisation;
- sie „nicht unterbrechen“ meldet (unten).

### „Nicht unterbrechen“ (`unterbrechung_sperren`, ab Saalburg 202611301537)

Für Apps, deren Arbeit ein Neustart oder Einfrieren beschädigen würde – z. B. eine
Maschinensteuerung während eines Programmlaufs. Nur die App entscheidet, wann das gilt; sie
soll es so kurz wie möglich melden (bei einer Fräse: nur, solange ein Programm läuft – Joggen,
Referenzfahrt oder Handeingaben brauchen es nicht).

- **app.conf**: `unterbrechung_sperren = ja` (im Installationsdialog: „Darf Unterbrechungen
  aufhalten“). Optional `unterbrechung_datei = <Pfad relativ zu $HOME>`, z. B.
  `prefix/drive_c/ProgramData/Saalburg/fraese.txt` (nur `A–Z a–z 0–9 . _ -` und `/`, kein `..`,
  höchstens 127 Zeichen). Nicht zusammen mit `laeufer = ja`; auf dem Testplatz wirkungslos.
  Ab Saalburg 202611301727 kann der Nutzer es unter Einstellungen → Apps & Rechte („Nicht
  unterbrechen“) abschalten – dann endet eine laufende Sperre sofort und `BESCHAEFTIGT an`
  antwortet mit `FEHLER`.
- **Weg 1 – Zustandsdatei** (für Programme, die nur Dateien schreiben können, z. B. Windows-
  Programme unter Wine): erstes Zeichen `2` = nicht unterbrechen (Rest der Zeile wird als Grund
  angezeigt), `0` oder `1` = frei. Saalburg liest sie jede Sekunde (nur eine reguläre Datei bis
  256 Bytes, keine Links). Fehlt sie, ist die App frei – außer sie war in diesem Lauf der App
  schon da: dann gilt „unklar“ wie `2`; anderer Inhalt ebenso (beides erst nach 3 s, damit
  Löschen und Neuschreiben nicht stört). Ab Saalburg 202611301727 **ohne Zeitgrenze**: gilt,
  solange die App läuft und die Datei `2` sagt (vorher 12 h ab dem letzten Schreiben).
- **Weg 2 – Dienst der Oberfläche**: `BESCHAEFTIGT an <Grund>` / `BESCHAEFTIGT aus`, bequem
  `saalburg beschaeftigt an "Programm läuft"` bzw. `sb.beschaeftigt(True, "…")` (Abschnitt 3);
  Antwort `OK bis HH:MM`. Erneutes `an` verlängert.
- **Zeitgrenze** (nur Weg 2): 12 h ab dem letzten `an`, dann hebt Saalburg die Sperre auf und
  meldet es in der Leiste. Wer länger braucht, meldet zwischendurch erneut. Endet die App, endet
  die Sperre sofort (beide Wege).
- **Solange es gilt**: Leiste „Nicht unterbrechen: <App>“; die App wird nicht eingefroren oder
  ausgelagert und ist vor dem Kernel geschützter als andere (`oom_score_adj` −900); der
  Speicherwächter beendet sie an ihrer Grenze nicht, sondern meldet es (die harte Grenze
  `memory.max` gilt weiter – eine passende Speichergrenze bleibt Sache der App; ab Saalburg
  202611301727 warnt die Leiste früh: „<App> … nähert sich der Speichergrenze · Grenze
  erhöhen?“, erhöhen kann nur der Nutzer); System-Updates
  werden nicht eingespielt und nicht neu gestartet; der Einschaltknopf fragt „<App> läuft –
  wirklich ausschalten?“ (der zweite Druck schaltet nicht sofort aus); die Befehle
  `neustart`/`ausschalten` lehnen ab; geplante Claude-Aufträge warten, Läufer-Apps machen Pause.
  Ab Saalburg 202612041014 hält die Sperre auch externe Arbeit an: Läufer-Apps bekommen
  `sperre=ja` (Abschnitt 18), der Testplatz nimmt keine Aufträge an und beendet laufende
  Test-Apps (Abschnitt 15), Rechenaufträge anderer Rechner werden angehalten; die Leiste zeigt
  dazu „Fräse läuft – Läufer, Testplatz, Rechenaufträge pausiert“ (nur, was gerade an ist).
  Schaltet der Nutzer trotzdem aus (oder fällt der Strom aus), gilt wie immer `schliessen_frist`.
- **Lesbar für alle**: `/run/sperre/stand` (eine Zeile je App:
  `<kennung>\t<bis ms>\t<seit ms>\t<datei|unklar|befehl>\t<Name>\t<Grund>`, leer = frei; ohne
  Zeitgrenze steht bei `bis` 9999999999999), nur zur Anzeige.
  In der Sandbox einer App erst ab Saalburg 202701021823; davor „Permission denied“. Nicht lesbar heißt
  unklar, also warten.
- Mindestversion: `saalburg = 202611301537` – ältere Systeme kennen die Schlüssel nicht und
  lehnen die app.conf ab.

---

## 9. Claude-Anbindung

- **`verbindung = <Befehl>`**: Startet einen **MCP-Server über stdio**.
  - Der Server läuft **in der Sandbox der App**, unter ihrer Kennung und mit ihren Rechten.
    Er ist ein eigener Prozess, getrennt von der laufenden App.
  - Arbeitsordner ist `$HOME`, die Umgebung wie in Abschnitt 2, stderr geht nach
    `$HOME/verbindung.log`.
  - **Kanal zur laufenden App**: `$SAALBURG_APP_SOCKET` (= `$XDG_RUNTIME_DIR/app.sock`). Die
    laufende App hört dort (Unix-Socket, Rechte 0600), der MCP-Server verbindet sich bei jedem
    Werkzeugaufruf neu. Das Protokoll wählt die App (z. B. eine JSON-Zeile hin, eine zurück).
    Beide Prozesse haben dieselbe Kennung; claude und andere Apps kommen nicht an den Socket.
    Über `127.0.0.1` geht es **nicht**: App und MCP-Server haben ohne Netzrecht je einen eigenen
    Netz-Namensraum, abstrakte Unix-Sockets trennt Landlock.
  - Läuft die App nicht, soll das Werkzeug das klar sagen („… läuft gerade nicht – bitte
    öffnen“), statt zu warten. Der Server übersteht Neustarts der App, weil er je Aufruf neu
    verbindet.
  - Warum ein fester Socket und nicht „die laufende App ist selbst der MCP-Server“: Der
    MCP-Server lebt so lange wie die Sitzung in Claude Code, die App nicht. Schließt der Nutzer
    die App, bliebe Claude sonst mit einer toten Verbindung zurück (`/mcp` neu verbinden); so
    meldet das Werkzeug nur, dass die App zu ist, und klappt nach dem Öffnen wieder.
- **`steuerung = claude`**: Die App bietet Claude die Steuerung an. Der Nutzer stellt sie in den
  Einstellungen je App auf eine von drei Stufen:
  - **nein**: keine Verbindung;
  - **bei Bedarf** (Voreinstellung, ab Saalburg 202611251640; davor war die Steuerung bis zum
    Einschalten aus): Claude fordert die Steuerung mit einer kurzen Begründung an, der Nutzer
    bestätigt sie jedes Mal im Bestätigungsdialog am Bildschirm (Claude kann das nicht). Sie endet,
    wenn Claude sie zurückgibt, nach einer Zeit ohne Befehl oder wenn der Nutzer sie beendet (Klick
    auf „Claude steuert …“ in der Leiste, Windows-Taste+Esc – beides sofort). Die Zeit ohne Befehl
    ist 10 Minuten; ab Saalburg 202612151016 stellt der Nutzer sie je App ein (Einstellungen →
    Apps & Rechte → App → „Ende ohne Befehl“: 10 min als Voreinstellung, 30 min, 1 h, 4 h oder
    „bis zur Rückgabe“). „Bis zur Rückgabe“ endet trotzdem nach 8 Stunden ohne Befehl
    (Sicherheitsnetz). Nur der Nutzer am Bildschirm ändert das, weder Claude noch die App. Es gilt
    für Web-Apps, den Browser und Apps mit eigenem MCP-Server. Während der Steuerung zeigt die
    Leiste immer „Claude steuert …“, mit der Restzeit bzw. „bis zur Rückgabe“. Die Antwort auf
    `steuerung_anfordern` und `app steuerung stand` nennen Claude die geltende Zeit. Für Apps
    ändert sich nichts, und eine Mindestversion ist nicht nötig. Eine App, die länger gesteuert
    werden soll (etwa eine Buchhaltung bei einem langen Abgleich), kann im Store-Text darauf
    hinweisen;
  - **ja**: immer an (wie vor 202611251640 nach dem Einschalten).

  Bestehende Einstellungen bleiben, wie sie sind.
  - Claude erreicht den Server als `app verbinden <kennung>`. Bei Bedarf bietet die Verbindung
    zusätzlich die Werkzeuge `steuerung_anfordern` (Argument `begruendung`) und
    `steuerung_zurueckgeben` an; im Terminal `app steuerung anfordern|zurueckgeben|stand`.
  - **Eigener MCP-Server bei Bedarf**: Er startet erst mit der Freigabe und wird an ihrem Ende
    beendet (SIGTERM an seine Prozessgruppe). Bis dahin beantwortet die Verbindung `initialize` und
    `tools/list` selbst (nur die zwei Werkzeuge oben); danach meldet sie Claude Code
    `notifications/tools/list_changed` und reicht das `initialize` des Clients an den Server
    weiter. Der Server muss dafür nichts Besonderes können. Die Zeit ohne Befehl misst Saalburg an
    der Ein- und Ausgabe des Servers.
  - Die Leiste zeigt „⇄ <App>“ bzw. „Claude steuert <App>“ (bei Bedarf, solange erteilt, mit
    Restzeit; ein Klick darauf beendet die Steuerung).
- **Web-Apps** brauchen keinen eigenen Server, sie bekommen die Browser-Steuerung des Systems:
  - Werkzeuge: `seite_lesen`, `bildschirmfoto`, `klicken`, `eingeben`, `taste`, `oeffnen`,
    `scrollen`, `warten`, `zurueck`, `javascript`, ab Saalburg 202612231849 `datei_anhaengen`;
  - **Dateien anhängen** (`datei_anhaengen`, ab Saalburg 202612231849): legt eine Datei aus den
    Dokumenten der App in die Seite, ohne Dateidialog. `datei` ist der Name in den Dokumenten (vorher
    `app datei kopieren claude:/<datei> app.<kennung>:/`), das Ziel wie bei `klicken` (`nr`,
    `selektor`, `text` oder `x`/`y`): ein `<input type="file">` oder der Knopf, der sonst den Dateidialog
    öffnet. Die Seite sieht dasselbe wie bei einer Auswahl durch den Nutzer (`change`, `files`);
    abgeschickt ist damit nur, was die Seite von selbst hochlädt.
    - Voraussetzung: der Schalter „Dokumente“ der App (Voreinstellung aus) und, bei „bei Bedarf“, eine
      erteilte Steuerung. Schaltet der Nutzer „Dokumente“ aus, endet der laufende Server binnen
      weniger Sekunden. Nach dem Einschalten verbindet sich Claude neu (`/mcp`).
    - Nur echte Dateien in den Dokumenten: keine Links, nichts Verstecktes, kein `..`, keine absoluten
      Pfade.
    - Der Dateidialog für den Nutzer bleibt, wie er ist. Ziehen und Ablegen (Drop-Fläche ohne Dateifeld)
      und `showOpenFilePicker()` bedient das Werkzeug nicht.
    - Test-Apps auf dem Testplatz: nicht freigegeben, das Werkzeug meldet das.
  - **Hinweise für Claude** (ab Saalburg 202612151746): Eine Web-App kann im Paket die Datei
    `claude_hinweise.txt` mitbringen (`apps/<kennung>/claude_hinweise.txt` im Katalog), z. B.
    „Kaufen, bestellen, bezahlen: nie eigenständig, nur nachdem der Nutzer es im Chat
    ausdrücklich bestätigt hat.“ Saalburg gibt den Text Claude in den Anweisungen der Verbindung
    (`app verbinden <kennung>`, MCP-`instructions`) und noch einmal in der Antwort auf
    `steuerung_anfordern` bzw. `app steuerung anfordern` – ausdrücklich als Hinweis des
    Herausgebers, der einschränkt, aber keine Rechte erweitert und keine Regel von Saalburg
    oder des Nutzers aufhebt. Regeln: nur Text in UTF-8, höchstens 800 Bytes, Zeilenumbrüche
    werden zu Leerzeichen; `katalog_bauen.py --pruefen` prüft Länge und Zeichen. Ältere Systeme
    übergehen die Datei (keine Mindestversion nötig; wer sich auf den Hinweis verlassen will,
    setzt `saalburg = 202612151746`). Der Installieren-Dialog zeigt ihn nicht.
  - Technik: DevTools-Pipe, nie ein offener Port. Ihr anderes Ende hält ein Systemprozess
    außerhalb der Sandbox der App; die App und Claude kommen nur während einer erteilten
    Steuerung an die Browser-Steuerung heran.
  - **Ohne Neustart** (ab Saalburg 202612072147): Bei „bei Bedarf“ und „ja“ läuft Chromium immer
    mit dieser Pipe, ohne Freigabe aber gesperrt – Seiten sehen dann `navigator.webdriver = false`.
    Chromium zeigt dabei keine Warnleiste zu Befehlszeilen-Flags mehr (ab Saalburg 202612151637;
    davor dauerhaft „nicht unterstütztes Befehlszeilen-Flag …“ über der Seite).
    Erteilt der Nutzer die Steuerung oder endet sie, läuft die App einfach weiter: kein Neustart,
    kein Neuladen; Formulare, Wiedergabe und Anmeldungen bleiben.
  - **Während der Steuerung melden alle Seiten `navigator.webdriver = true`** (auch neu
    geöffnete Tabs); manche Dienste sperren dann (z. B. Reddit). Saalburg versteckt das bewusst
    nicht; Chromium zeigt dazu den Hinweis „Chrome wird von automatisierter Testsoftware
    gesteuert“, die Seite wird dadurch etwas niedriger (`resize`). Endet die Steuerung, ist es
    sofort wieder `false` und der Hinweis weg, ebenfalls ohne Neuladen.
  - Fällt die Browser-Steuerung aus, läuft die App weiter; Claude bekommt „Steuerung gestört“, bis
    die App neu geöffnet wird. Wer die Stufe von „nein“ auf „bei Bedarf“ oder „ja“ stellt, öffnet
    die App einmal neu (sonst startet Saalburg sie bei der ersten Freigabe einmal neu).
  - Bis Saalburg 202612072147 lief Chromium bei Bedarf im Alltag ohne Pipe und startete für die
    Steuerung neu (Profil, Anmeldungen und Tabs blieben, der Zustand der Seite nicht).
- **Claude kann nicht**:
  - Bestätigungen geben (Installationen, Rechte, Dateizugriffe) – weder am Bildschirm noch aus
    der Ferne; Updates ohne neue Rechte aus dem öffentlichen Katalog spielt Claude ab Saalburg
    202612071819 allerdings ohne Rückfrage ein (Abschnitt 12);
  - Tastatur oder Maus der Oberfläche bedienen;
  - Bildschirmfotos fremder Fenster machen;
  - die Daten einer App ohne Freigabe lesen.

  Was Claude mit der App tun soll, muss die App als MCP-Werkzeug anbieten.
- **Werkzeug-Apps für Claude** (ab Saalburg 202611271230): Eine Werkzeug-App (`werkzeug = ja`)
  kann der Nutzer auch für Claude freigeben; ihre Befehle aus `bin/` stehen dann im PATH von
  Claude und laufen als claude. Abschnitt 19.

---

## 10. Web-Apps

- **Chromium 158** im App-Modus (ohne Browserleiste), Wayland, GPU-Beschleunigung, Sprache
  Deutsch (Oberfläche und `Accept-Language`; vor Saalburg 202611231841 fehlte die deutsche
  Sprachdatei, Chromium war englisch). Ab Saalburg 202612052325 kommt Chromium aus der
  **Laufzeit `chromium`** (Abschnitt 21): Sie wird mit der ersten Web-App im selben Dialog
  installiert und einzeln aktualisiert; eine neue Version gilt ab dem nächsten Start der App.
  Solange sie fehlt, startet das Chromium des Systems – ab Saalburg 202612062219 gibt es keines
  mehr (Abschnitt 21, „Ohne Chromium im System“). Wer eine bestimmte Version braucht,
  schreibt `laufzeit = chromium >=<version>` in die `app.conf` (sonst nichts nötig).
- **Hardware-Videodekodierung** (ab Saalburg 202611272346): Mit Recht `gpu` (Web-Apps: Standard
  an) dekodiert Chromium Videos über VA-API auf der Grafikkarte (AMD: H.264, HEVC, VP9, je nach
  Karte AV1; Intel N100: auch AV1). Saalburg prüft vor jedem Start, ob ein Treiber antwortet,
  sonst wie bisher per Prozessor. Der Nutzer kann es unter Einstellungen → Aussehen & Schrift →
  „Hardware-Videodekodierung“ abschalten (gilt beim nächsten Start der App). Kann die
  Grafikkarte VP9, aber kein AV1, melden YouTube-Seiten (`*.youtube.com`,
  `*.youtube-nocookie.com`) AV1 als nicht abspielbar, damit YouTube VP9 wählt. Web-Apps müssen
  nichts tun.
- **Profil je App** in `$HOME/.cache/profil`, mit getrennten Anmeldungen.
- **Zuletzt offene Seite**: Beim nächsten Start öffnet Saalburg die zuletzt besuchte Seite
  derselben Herkunft wie die `url`. Ab Saalburg 202612151746 nicht mehr, wenn sie nach
  Anmeldung, Zwei-Faktor-Bestätigung oder Rücksprung aussieht – Pfadteile wie `login`,
  `signin`, `2fa`, `mfa`, `otp`, `auth`, `oauth`, `sso`, `verify`, `confirm`, `callback`,
  `new-device`, `reset`, Parameter wie `token`, `code`, `state`, `ticket`, `nonce` (auch im
  Fragment) oder ein langer Hex-/Base64-Schlüssel im Pfad; dann gilt die `url`.
- **Passwörter, Cookies und Anmelde-Token verschlüsselt je App** (ab Saalburg 202611261259):
  Chromium läuft mit `--password-store=gnome-libsecret` und holt sein Geheimnis beim Start
  über den **Schlüsseldienst** des Systems (Secret Service, `org.freedesktop.secrets`). Jede
  Kennung hat ihr eigenes Geheimnis; der Dienst gibt es nur an diese UID heraus (der Kernel
  sagt ihm, wer fragt), es liegt außerhalb des Profils unter `/daten/system` und ist für die
  App nicht als Datei lesbar. Im Profil stehen Passwörter und Cookies damit als `v11` (vorher
  `v10` mit Chromiums festem, öffentlich bekanntem Schlüssel – praktisch Klartext). Für den
  Nutzer ändert sich nichts: keine Abfrage, kein Schlüsselbund-Passwort.
  - **Umzug**: Vor jedem Start schlüsselt Saalburg noch vorhandene `v10`-Einträge des Profils
    (Cookies, gespeicherte Passwörter, Anmelde-Token und Zahlungsdaten in `Web Data`) auf den
    Schlüssel der App um. Anmeldungen bleiben erhalten, niemand muss sich neu anmelden.
  - **Antwortet der Schlüsseldienst nicht**, startet eine Web-App, deren Profil schon einen
    Schlüssel hat, nicht (Meldung in der Leiste) – Chromium könnte die Anmeldungen sonst
    nicht lesen und verwürfe sie.
  - **Entfernen mit Daten** löscht auch das Geheimnis; eine neue Installation beginnt mit
    einem neuen.
  - Der „Bus“ unter `/run/schluessel/bus` ist kein allgemeiner D-Bus: Er kennt nur den Secret
    Service (für jeden anderen Namen „nicht vorhanden“, also z. B. keine Benachrichtigungen
    oder Portale) und leitet nichts zwischen Programmen weiter. Native Apps erreichen ihn nur mit
    `schluesseldienst = ja` (nächster Unterabschnitt); andere eigene Geheimnisse legt eine App in
    ihrem `$HOME` ab.
  - Grenze: Wer die ganze Saalburg-Platte hat, hat auch die Geheimnisse (die Platte ist nicht
    verschlüsselt). Geschützt ist das Profil, wenn es allein kopiert wird, und vor anderen Apps.
- **Flags, die Saalburg setzt**:
  - `--force-dark-mode`: Seiten sehen `prefers-color-scheme: dark`;
  - Grundzoom passend zur Schriftgröße der Oberfläche (28 px = 100 %), als **Seitenzoom** im
    Profil (`partition.default_zoom_level`), nicht als erzwungener Gerätefaktor: Der Puffer
    passt genau zum Fenster, `devicePixelRatio` folgt dem Zoom (z. B. 1,14). Eigene
    Zoomstufen je Seite (Strg+Plus/Minus) bleiben erhalten. Seiten daher mit relativen Größen
    und Media Queries bauen, nicht mit festen Pixelbreiten fürs Fenster;
  - `--disable-background-networking`, `--disable-component-update`;
  - Übersetzen und MediaRouter sind aus, ebenso das Secret-Portal (`DbusSecretPortal`);
  - `--password-store=gnome-libsecret` (Schlüsseldienst, siehe oben; vorher `basic`).
- **Erweiterungen**: keine eigenen. Saalburg lädt nur seine eigenen: das Saalburg-Aussehen
  (unten) und ab Saalburg 202612170915 „im App-Fenster“ (nächster Punkt).
- **Neue Tabs und Popups** (ab Saalburg 202612170915): Navigation bleibt im App-Fenster.
  - Was Chromium sonst als neuen Tab öffnet – Links mit `target="_blank"` (auch mit
    `rel="noopener"`), Strg-, Umschalt- und Mittelklick, „Link in neuem Tab öffnen“,
    `window.open(url)` ohne Fenstermerkmale, auch `w = window.open(); w.location = url` –, öffnet
    im App-Fenster selbst: Die Seite wird durch das Ziel ersetzt, Zurück führt zurück. Es entsteht
    kein Browserfenster mit Tableiste mehr, und andere Fenster werden nicht verdrängt. Das gilt
    für jede Web-App und jede Steuerungsstufe (auch „nein“).
  - Technik: eine Erweiterung von Saalburg mit dem einzigen Recht `webNavigation`; sie liest
    keine Seiten und schickt nichts ins Netz. Sie erfährt vom neuen Tab, bevor er etwas zeigt,
    öffnet seine Adresse im App-Fenster und schließt ihn. Chromium hat die Adresse dann meist
    schon einmal angefragt (die Anfrage bricht ab); Seiten sollen sich auf diesen einen
    zusätzlichen Abruf nicht verlassen und ihn nicht stören lassen.
  - **Echte Popups** – `window.open(url, name, "width=…,height=…")` oder andere Fenstermerkmale,
    z. B. Anmeldefenster („Mit … anmelden“), die über `window.opener`/`postMessage`
    zurückmelden – bleiben eigene Fenster ohne Tableiste und behalten `window.opener`. Die
    Oberfläche zeigt sie schwebend über dem App-Fenster, mit Rand und einer Kopfzeile (Titel,
    „ד zum Schließen, Ziehen verschiebt innerhalb des Platzes); sie nehmen keinen eigenen Platz.
    Ist ein Popup größer als der Platz, passt die Oberfläche es ein (die Seite bekommt ein
    `resize`). Es hat die Tastatur, bis der Nutzer ins App-Fenster klickt; ein Klick ins Popup
    holt sie zurück. Windows-Taste+Q schließt zuerst das Popup.
  - Unverändert: was aus einem Popup heraus als neuer Tab geöffnet wird (bleibt ein eigenes,
    schwebendes Fenster), neue Fenster ohne http(s)-Adresse (z. B. Strg+N oder per
    `document.write` gefülltes `about:blank`) und Adressen anderer Hosts – sie öffnen wie bisher
    im Profil der App, jetzt im App-Fenster. Der mitgelieferte Browser hat weiter Tabs.
  - Für Web-Apps heißt das: Wer einen Inhalt neben der App zeigen will, öffnet ein Popup mit
    Fenstermerkmalen; `target="_blank"` führt im App-Fenster weg (Zurück kommt wieder). Eine
    Mindestversion ist nicht nötig.
- **Saalburg-Aussehen**: Bringt das Paket ein `aussehen.css` (optional `aussehen.js`) mit,
  baut Saalburg daraus eine Erweiterung ohne Rechte, nur für den Host der Start-URL und seine
  Unterdomänen, geladen bei `document_start` in allen Frames.
  - **Abschalten**: Der Nutzer kann es in den Einstellungen („An Saalburg angleichen“)
    abschalten. Mit `angleichen = nein` in der app.conf ist es für die App aus und erscheint
    dort nicht; Voreinstellung `ja`. Nur `ja`/`nein`, ab Saalburg 202611221956 (ältere
    Versionen lehnen den Schlüssel als unbekannt ab, also `saalburg` mindestens so setzen).
  - **Regeln**: nur `var(--saalburg-…)`, keine eigenen Farbwerte oder Schriften (siehe
    `CLAUDE.md`).
  - **Variablen** aus `/usr/lib/osproto/aussehen/saalburg.css`:

  | Variable | Bedeutung |
  |---|---|
  | `--saalburg-grund` | Hintergrund der Seite |
  | `--saalburg-seite` | Seitenleisten, dunkler als der Grund |
  | `--saalburg-karte`, `--saalburg-karte-hell` | Flächen, Karten bzw. hervorgehobene Karte |
  | `--saalburg-linie` | Trennlinien, Ränder |
  | `--saalburg-text`, `--saalburg-hell`, `--saalburg-leise`, `--saalburg-aus` | Text normal, betont, leise, deaktiviert |
  | `--saalburg-akzent`, `--saalburg-akzent-hell`, `--saalburg-blau` | Akzent (Links, Knöpfe), Hover, Flächen-Akzent |
  | `--saalburg-gut`, `--saalburg-warn`, `--saalburg-fehler` | Erfolg, Warnung, Fehler |
  | `--saalburg-wasch`, `--saalburg-wasch-mehr`, `--saalburg-akzent-wasch` | halbdurchsichtige Hover- und Auswahlflächen |
  | `--saalburg-schrift-text` | Fließtext-Schrift (Nutzerwahl, über fontconfig `sans-serif`) |
  | `--saalburg-schrift-fest` | feste Schrift für Code und Terminal (Nutzerwahl, `monospace`) |
  | `--saalburg-schrift` | wie `--saalburg-schrift-text` (älterer Name, bleibt gültig) |
  | `--saalburg-akzent-text`, `--saalburg-auswahl`, `--saalburg-info` | Text auf Akzentfläche, Markierung, Hinweis (ab Saalburg 202611240808) |
  | `--saalburg-abstand`, `--saalburg-rundung` | Abstand-Grundmaß und Eckenradius bei 100 % (der Seitenzoom skaliert sie; ab Saalburg 202611240808) |

  Die Schriftwahl des Nutzers (Einstellungen → Darstellung) steht in
  `/daten/system/schrift/fonts.conf` und gilt für Web-Apps beim nächsten Start. Eigene
  Schriftnamen oder `@font-face` in `aussehen.css` lehnt die Katalogprüfung ab.
  Ab Saalburg 202612171102 ersetzt fontconfig gängige Windows- und Mac-Schriften so, dass Chromium
  den Ersatz annimmt (Segoe UI, Calibri, Helvetica Neue u. ä. → Fließtext-Schrift, Consolas, Menlo
  u. ä. → feste Schrift, Cambria und Georgia → DejaVu Serif); Seiten, die nur solche Namen ohne
  allgemeine Familie nennen, erschienen vorher in Chromiums Standardschrift mit Serifen.
  Ab Saalburg 202612171348 nimmt Chromium die Schriftwahl auch für seine eigenen Standardschriften
  (Web-Apps und Browser, ab dem nächsten Start): Text ohne Schriftangabe und `sans-serif` erscheinen
  in der Fließtext-Schrift, `monospace` in der festen Schrift, `serif` in Liberation Serif (bzw. im
  Fließtext, wenn er selbst Serifen hat); Seiten mit eigenen Schriften ändern sich nicht, und eine
  Schrift, die der Nutzer in Chromium selbst eingestellt hat, bleibt.

  `saalburg.css` setzt außerdem `color-scheme: dark`, Bildlaufleisten, Markierung und
  Fokusrahmen.
- **Einschränkungen**:
  - Ein Dateidialog öffnet nur die Ordner der App, praktisch `Dokumente` (Lesezeichen in der
    Seitenleiste). Andere Dateien holt der Nutzer mit Windows-Taste+O dorthin. Ab Saalburg
    202611241934 erscheint der Dialog (GTK) sofort auf dem Platz der Web-App, hat die Tastatur und ist
    deutsch.
  - Keine Web-Benachrichtigungen ans System (Chromium kennt den Dienst nicht), kein
    Teilen-Dialog, keine Kamera, kein Mikrofon.
  - Keine Erweiterungen aus dem Web Store.

### Schlüsseldienst für Programme mit eigenem Chromium (`schluesseldienst = ja`, ab Saalburg 202612240615)

Ein natives Programm (`art = programm`), das sein eigenes Chromium mitbringt, bekommt mit
`schluesseldienst = ja` denselben Schutz wie eine Web-App. Ohne ihn bleibt nur
`--password-store=basic`: Cookies und Passwörter liegen dann als `v10` mit einem öffentlich bekannten
Schlüssel im Profil, und wer das Profil kopiert, hat die Anmeldungen.

**Was die App bekommt**
- `DBUS_SESSION_BUS_ADDRESS=unix:path=/run/schluessel/bus` und den Zugang zu diesem Socket (Gruppe
  `schluesselbus`). Ohne die Angabe gibt es beides nicht (`EACCES`).
- Ein eigenes Geheimnis. Der Dienst nimmt die UID, die der Kernel für die Verbindung meldet; was die
  App selbst über sich angibt, zählt nicht. An das Geheimnis einer anderen App kommt sie nie.
- **Lebenslauf**: Ein Update und das Entfernen ohne Daten behalten das Geheimnis, Entfernen mit Daten löscht es.
  Eine Test-App (Abschnitt 15) hat ein eigenes, auch wenn dieselbe Kennung echt installiert ist.
- **Dialog**: „Eigener Schlüssel (Schlüsseldienst)“. Bringt erst ein Update die Angabe mit, ist das ein
  neues Recht, das der Nutzer am Bildschirm bestätigt. Einen Schalter in den Einstellungen gibt es
  nicht: Ohne den Schlüssel wären die Anmeldungen im Profil verloren.

**Was die App mitbringt**: `libdbus-1.so.3`, passend zu ihrer libc (Chromium ist dagegen gelinkt).
`libsecret`, glib-Dienste oder ein D-Bus-Dienst sind nicht nötig. Voraussetzung ist ein Chromium, das
den Secret Service selbst anspricht; geprüft sind die Fassungen 156 und 158 mit glibc und 158 mit musl. Fassungen und andere
Programme, die über `libsecret` gehen, funktionieren nicht: Der Dienst kennt nur den Weg von Chromium,
Einträge anlegen oder ändern kann niemand.

**Starten** – vor jedem Start zuerst der Umzug, dann Chromium:

```sh
#!/bin/sh
# Noch ohne LD_LIBRARY_PATH: chromium-profil ist ein Programm des Systems (musl)
PROFIL="$HOME/profil"                       # der Ordner aus --user-data-dir
/usr/lib/osproto/chromium-profil schluessel "$PROFIL"
[ $? = 3 ] && exit 1                        # nicht starten, siehe unten
exec /daten/apps/<kennung>/aktuell/chrome --password-store=gnome-libsecret \
     --user-data-dir="$PROFIL" …
```

- `chromium-profil schluessel <profil>` schlüsselt vorhandene `v10`-Einträge (Cookies, Passwörter,
  Anmelde-Token) auf den Schlüssel der App um. Wer bisher mit `basic` lief, bleibt angemeldet. Der
  Aufruf bleibt dauerhaft im Startweg: Ist der Dienst beim allerersten Start nicht da, schreibt Chromium `v10`,
  und der nächste Start holt das nach.
- Nur aufrufen, wenn mit diesem Profil **kein Chromium läuft** (ein zweiter Start, der nur das
  offene Fenster holt, lässt ihn weg).
- **Rückgabe 0**: starten. **Rückgabe 1**: Fehler, z. B. Profilordner nicht beschreibbar; ins
  Protokoll schreiben, starten ist erlaubt.
- **Rückgabe 3**: Der Dienst antwortet nicht (gewartet wird bis zu 20 s), das Profil hat aber schon
  einen Schlüssel. **Chromium nicht starten**, auch nicht ersatzweise mit `basic`: Es könnte die
  Anmeldungen nicht lesen und verwürfe sie. Saalburg meldet in der Leiste „Anmeldungen gesperrt“; hat
  die App ein eigenes Fenster, zeigt sie dort dasselbe („Bitte Saalburg neu starten“). Nie das Profil
  löschen.
- `LD_LIBRARY_PATH` einer mitgebrachten glibc erst **nach** diesem Aufruf setzen (oder ihn mit
  `env -u LD_LIBRARY_PATH` starten): Liegt dort auch eine `libsqlite3.so.0` für glibc, lädt das
  Programm des Systems diese und startet nicht (Rückgabe 127).
- **Kein Weg zurück ohne neue Anmeldung**: Eine ältere Fassung der App mit `basic` kann `v11` nicht
  lesen. Das gilt auch für `app zurueck`.
- Prüfen: In `Default/Cookies` (SQLite) beginnt `encrypted_value` mit `v11`.

In der `app.conf` dazu `saalburg = 202612240615`: Ältere Systeme kennen die Angabe nicht und lehnen das
Paket ab.

### Mitgelieferter Browser (ab Saalburg 202611231841)

Saalburg bringt einen allgemeinen Browser mit (Kachel „Browser“): Chromium mit Tabs und
Adressleiste, kein App-Modus. Er ist Teil des Systems und wird mit dem System-Update
aktualisiert, nicht über den Katalog; die Engine selbst kommt ab Saalburg 202612052325 aus der
Laufzeit `chromium` (Abschnitt 21), wie bei den Web-Apps.
- **Sandbox wie eine Web-App**: Kennung `browser`, Daten `/daten/appdaten/browser`, eigenes
  Profil; kein Zugriff auf die Profile und Anmeldungen der Web-Apps, auf Claudes Dateien oder auf
  den Rest von `/daten`. Rechte (Netz, GPU, Ton, Hintergrund, Dokumente für Claude) wie bei
  Web-Apps in den Einstellungen.
- **Eigene Chromium-Richtlinien**, nur für den Browser: Suche über Google (deutsch) ohne
  Vorschläge beim Tippen (vor Saalburg 202611240808: DuckDuckGo), Übersetzen nur auf Anfrage
  (Chromium bietet es an, Rechtsklick → „Übersetzen“; nie automatisch, ab Saalburg 202611240808),
  kein Safe Browsing (ab Saalburg 202611241046 abgeschaltet und ohne Netz im Hintergrund wie bei
  Web-Apps: Google gibt dem mitgelieferten Chromium die Listen nicht, die Schnittstelle ist nur
  nicht-kommerziell frei; vor Schadseiten schützt der DNS-Schutz, Abschnitt 7), kein
  Passwortspeicher und kein Autofill,
  Drittanbieter-Cookies gesperrt, keine Telemetrie,
  kein Hintergrundbetrieb, keine Komponenten-Updates, keine Erweiterungen, Benachrichtigungen,
  Standort, Kamera und Mikrofon gesperrt, `file://` nur für die Startseite und die eigenen
  Dokumente. Die Web-Apps behalten ihre bisherigen Richtlinien.
- **Darstellung**: dunkel (`--force-dark-mode`, Seiten sehen `prefers-color-scheme: dark`),
  Oberfläche in Saalburg-Blau, Systemtitelleiste (Rahmen von Saalburg, keine eigenen Knöpfe für
  Minimieren, Maximieren, Schließen; ab Saalburg 202611240808), Seitenzoom nach Schriftgröße wie bei Web-Apps; Webseiten selbst
  bleiben unverändert (kein Saalburg-Aussehen).
- **Startseite und Neuer Tab**: lokale Seite ohne Skript und ohne Netz. Nach einem Neustart
  öffnet er die Tabs der letzten Sitzung.
- **Downloads** landen in `/daten/appdaten/browser/Dokumente`; weitergegeben wird wie bei allen
  Apps über den Dateidienst.
- **Steuerung durch Claude**: angeboten, Stufen wie bei Web-Apps (Abschnitt 9; ab Saalburg
  202611251640 Voreinstellung „bei Bedarf“, davor aus bis zum Einschalten). Die Werkzeuge wirken
  auf den sichtbaren Tab; dazu `tabs`, `tab_wechseln`, `tab_neu`, `tab_schliessen`. Ab Saalburg
  202612072147 ohne Neustart (wie Web-Apps); davor kamen beim Neustart für die Steuerung alle
  Tabs wieder.
- **Links aus Apps** (ab Saalburg 202612222018): Apps starten keinen Browser, auch keinen in ihrer
  eigenen Sandbox. `xdg-open <URL>` (Wine, GTK, Qt, Pythons `webbrowser` rufen es auf) und
  `saalburg link <URL>` geben eine `http(s)`-Adresse an Saalburg (Dienst `LINK`, Abschnitt 3): Die
  Leiste zeigt sie, ein Klick des Nutzers öffnet sie als neuen Tab im Browser; hat die App gerade
  die Tastatur, liegt sie auch in der Zwischenablage. Andere Ziele (Dateien, `file:`, `mailto:`)
  lehnt `xdg-open` mit Rückgabe 3 ab. Bis dahin startete `xdg-open` über xdg-utils ein Chromium mit
  den Rechten der App (ohne Netzrecht: „ERR_INTERNET_DISCONNECTED“), ab Saalburg 202612062219 gab
  es in Apps gar kein `xdg-open`. Wer ältere Systeme unterstützt, legt Links zusätzlich in die
  Zwischenablage oder zeigt sie als Text.


---

## 11. Laufzeiten und Bibliotheken

Im System sind unter anderem diese Pakete (Alpine 3.24, Stand des Images):

| Bereich | Pakete |
|---|---|
| Shell, Werkzeuge | busybox 1.37, bash 5.3, nano, less, git, curl, ripgrep, poppler-utils (pdftoppm), alsa-utils; ab Saalburg 202611271230 GNU coreutils 9.11, findutils 4.10, grep 3.12, sed 4.9 (statt der gleichnamigen busybox-Befehle, z. B. `find -printf`, `sed -z`, `grep -P`, `date -d`; `ps`, `mount`, `pgrep` bleiben busybox); ab Saalburg 202612031701 `zip` 3.0 und `unzip` 6.0 (Info-ZIP), ab Saalburg 202612070829 eigene `zip`/`unzip` mit denselben gängigen Aufrufen (zip `-r -q -j -x -u -y -0…-9 - -@`, unzip `-l -v -t -p -o -n -q -j -d -x` und Muster; Deflate, ZIP64, UTF-8-Namen; keine Verschlüsselung, unbekannte Optionen → Fehler, unzip entpackt höchstens 16 GiB je Aufruf, mehr mit `SAALBURG_UNZIP_GRENZE`) |
| Python | **python3 3.14** mit numpy 2.4, scipy 1.17, Pillow 12.2, PyYAML, requests, pip; **numba 0.68** und llvmlite (selbst gebaut, gegen LLVM 22) |
| Grafik | Mesa 26.1 (EGL, GLES, GBM, Iris), libdrm, libxkbcommon, cairo, pango, harfbuzz, freetype 2.14, fontconfig |
| GUI-Toolkits | GTK 3.24 und GTK 4.22 – **nur noch über die Laufzeit `chromium`** (ab Saalburg 202612052325, Abschnitt 21; davor als Abhängigkeit von Chromium im System) |
| Ton | alsa-lib 1.2 |
| Medien | gstreamer 1.28 und die ffmpeg-Bibliotheken (libavcodec, libavformat, libavutil) – **nur noch über die Laufzeit `chromium`** (ab Saalburg 202612052325, Abschnitt 21) |
| Sonstiges | sqlite, zlib, libpng, libjpeg-turbo, libgomp (OpenMP), ca-certificates |
| Packen | `zstd` (ab Saalburg 202611261611, für `app packen --zstd`) |
| Virtuelle Maschinen | KVM im Kernel (`/dev/kvm`, Recht `kvm`). QEMU selbst ist ab Saalburg 202612031701 **nicht** im System und auch keine Werkzeug-App: eine App mit `kvm = ja` bringt es selbst mit (Abschnitt 17, Beispiel VM-Läufer); von 202611260908 bis dahin lag QEMU 11.0 unter `/usr/bin` und `/usr/share/qemu` |
| Schriften | DejaVu, Open Sans, Terminess (Nerd Font Mono, `monospace`); `fc-match monospace`/`sans-serif` folgt der Nutzerwahl; ab Saalburg 202611271230 Liberation Sans/Serif/Mono (metrisch gleich zu Arial, Times New Roman, Courier New; `/usr/share/fonts/liberation`, auch unter `/usr/share/fonts/truetype/liberation`); ab Saalburg 202612141209 Noto Color Emoji (farbige Emoji, `fc-match emoji`, `/usr/share/fonts/noto/NotoColorEmoji.ttf`; cairo/pango, Chromium und die Oberfläche nehmen sie für Emoji von selbst) |

Prüfen lässt sich das auf Saalburg:
- Paketliste: `apk info -v` im Systemabbild ist lesbar, `apk add` geht nicht;
- Python-Pakete: `python3 -c "import numpy; print(numpy.__version__)"`.

Hinweise:
- **Eigene Abhängigkeiten** gehören ins Paket der App:
  - statisch gelinkte Programme (z. B. Zig, Go) oder musl-Builds;
  - Python-Pakete als reine Python-Dateien oder als musllinux-Wheels, entpackt im Paket.
  - `pip install` zur Laufzeit geht nur mit Netzrecht und nur nach `$HOME`, PEP 668 sperrt
    das System-Python.
- **Größe**: Ein Paket darf bis 1 GB groß sein und bis 20 000 Einträge haben, `app.conf` bis
  4000 Bytes. Ab Saalburg 202611261611 gibt es komprimierte Pakete (OSAPP2) bis 2 GB, entpackt
  bis 4 GB und bis 100 000 Einträge; der Katalog baut sie selbst, wenn ein Paket über 90 MB
  oder 20 000 Einträge hat. Große Archive (Compiler, Laufzeiten) nicht in Git und nicht beim
  ersten Start nach `$HOME` entpacken, sondern per `entpacken.conf` beim Bauen ins Paket
  (README des Katalogs, Abschnitt 19).
- **Werkzeuge anderer Apps** statt doppelt mitbringen: `werkzeuge = zig >=1.1` (Abschnitt 19).
- **Neue Systempakete**: Was nur im System fehlt (Bibliothek, Schrift), als Issue im
  Saalburg-Repo beantragen, nicht im Paket nachbauen.
- **GTK, gstreamer, ffmpeg** (ab Saalburg 202612052325): Sie gehören zur Laufzeit `chromium`,
  nicht mehr zum System – ab Saalburg 202612062219 liegen sie auch nicht mehr dort (mit Chromium
  aus dem Abbild genommen). Native Apps dürfen sich nicht darauf verlassen und auch nicht auf die
  Laufzeit (die sehen nur Web-Apps, der Browser und Claude): Wer ein Toolkit oder
  Medien-Bibliotheken braucht, bringt sie im eigenen Paket mit (statisch gelinkt oder mit
  RUNPATH `$ORIGIN`, Abschnitt 19) – oder zeichnet selbst über Wayland/EGL und gibt Ton über
  alsa-lib aus. Weiter zugesagt bleiben: Mesa (EGL, GLES, GBM), libdrm, libva mit den Treibern,
  Wayland, libxkbcommon, cairo, pango, harfbuzz, freetype, fontconfig, alsa-lib und die
  Bibliotheken unter „Sonstiges“.

### Prozessor: Befehlssatz

Alle Rechner, auf denen Saalburg läuft, haben AVX2 und FMA (`x86_64_v3`). Nutzt es, wo es
wirklich rechnet (Bildverarbeitung, Geometrie, Simulation); für alles andere bringt es kaum
etwas.

- **Normale Apps**: für `x86_64_v2` bauen – Zig `-target x86_64-linux-musl -mcpu x86_64_v2`
  (bzw. `-Dcpu=x86_64_v2` mit `build.zig`), GCC/Clang `-march=x86-64-v2`, Rust
  `-C target-cpu=x86-64-v2`.
- **Rechenintensive Apps**: am besten beides – die heißen Funktionen zusätzlich mit AVX2
  übersetzen und per `cpuid` zur Laufzeit wählen. Ein reiner `x86_64_v3`-Build ist erlaubt.
- **Testen**: Das Testsystem ohne KVM (saalburg-test, QEMU) hat AVX2 standardmäßig **aus**
  (QEMU rechnet AVX2-Gather falsch; Chromium stürzte daran ab). Ein reiner v3-Build stürzt dort
  mit `SIGILL` (Illegal instruction) ab. Dann mit `SAALBURG_TEST_CPU=max` prüfen (nur für native
  Apps sinnvoll) oder auf dem Testplatz (Abschnitt 15) am echten Rechner.
- Numba/llvmlite im System erkennen die CPU selbst und brauchen nichts davon.

---

## 12. Befehle für Entwickler

Diese Befehle laufen als claude (oder ein anderer Benutzer), ohne root:

| Befehl | Zweck |
|---|---|
| `app schluessel-erzeugen <name>` | Schlüsselpaar für eigene Pakete (`~/.osapp/<name>.key/.pub`) |
| `app packen <ordner> <name.key> <ziel.osapp> [--zstd]` | Ordner mit `app.conf` signiert packen; prüft das Format. `--zstd`: komprimiert (OSAPP2, für große Pakete; ab Saalburg 202611261611) |
| `app pruefen <paket.osapp>` | Paket und Rechte ansehen, ohne zu installieren (OSAPP2: entpackt und gegen die Signatur geprüft) |
| `app katalog <ordner> <name.key> [titel]` | lokalen Katalog bauen (mit `store/<kennung>/` für die Store-Seite) |
| `app store liste` bzw. `app store daten` | Kataloge lesen (lesbar bzw. maschinenlesbar) |
| `app installieren <paket.osapp> [<werkzeug.osapp> …]`, `app store installieren <k>` | installieren; **der Nutzer bestätigt am Bildschirm**. Fehlende Werkzeuge der App kommen im selben Dialog mit (der Store holt sie aus dem Katalog) |
| `app liste`, `app zurueck <k>`, `app entfernen <k> [--daten]` | installierte Apps; Änderungen nur mit Bestätigung (`--daten` löscht auch `$HOME` der App) |
| `app einstellung [<k> <recht> ja\|nein]` | Rechte ansehen; Änderungen nur mit Bestätigung (`steuerung` auch `bedarf`; Rechte: `netzwerk`, `gpu`, `ton`, `drucken`, `dateien`, `hintergrund`, `kvm`, `kamera`, `auslagern`, `webansicht` (ab Saalburg 202612141952), `steuerung`) |
| `app einstellung <k> claude ja\|=<version> <N>h` bzw. `… claude nein`, `app werkzeuge [beenden <k>\|alle]` | Werkzeug-App für Claude freigeben (auf Zeit) – nur mit Bestätigung; Werkzeug-Apps, Freigaben, laufende Werkzeug-Bereiche (Abschnitt 19, ab Saalburg 202611271230) |
| `app verbindungen`, `app verbinden <k>` | MCP-Verbindungen zu Apps |
| `app steuerung anfordern <k> "<Begründung>"`, `app steuerung zurueckgeben <k>`, `app steuerung stand [k]` | Steuerung bei Bedarf (der Nutzer bestätigt am Bildschirm) |
| `app datei …` | Dateidienst (siehe 3) |
| `app system version` | laufende Saalburg-Version |
| `app laufzeit [chromium [--pfad\|--programm\|--info]]` | Laufzeiten: Version, vorherige, laufende Versionen, Nutzer; für den Aufrufer Ordner bzw. Programm (ab Saalburg 202612052325, Abschnitt 21) |
| `ton …`, `drucken …`, `webfenster <url>` | Ton, Drucken per IPP (claude; Apps über den Dienst), Web-Fenster neben Claude |
| `saalburg oeffnen\|speichern\|melden\|drucken …`, `notify-send` | Dienst der Oberfläche (nur in der Sandbox einer App, siehe 3) |

Einem neuen Herausgeber vertraut das System erst nach `app schluessel-vertrauen <name.pub>`
und einer Bestätigung am Bildschirm. Der öffentliche Katalog ist mit dem mitgelieferten
Schlüssel `saalburg-katalog` signiert.

### Wer Installationen und Updates bestätigt (ab Saalburg 202612071819)

- **Ohne Rückfrage**: Ein Update einer installierten App, Werkzeug-App oder Laufzeit aus dem
  öffentlichen Katalog (die App-Verwaltung prüft Katalog, Herausgeber und Prüfsumme selbst),
  das **keine neuen Rechte** bringt, darf Claude allein einspielen. „Keine neuen Rechte“ heißt:
  gleiche `art` und `url`, kein Recht dazu (`netzwerk`, `gpu`, `ton`, `kvm`, `kamera`,
  `webansicht`, `auslagern`, `laeufer`, `dienst`, `steuerung`, `verbindung`, `hintergrund`, `unterbrechung_sperren`,
  `drucken`, `werkzeug`), Listen nur gleich oder kürzer (`ordner` – auch nicht von „lesen“ zu
  „lesen und schreiben“ –, `netz_ziele`, `netzwerk = lan:…`, `fernzugriff`,
  `fernzugriff_sicher`, `netzlaufwerk`, `werkzeuge`, `netz_eingang`, `netz_internet`), Speichergrenze nicht höher, keine andere
  `laufzeit`. Versionsbindungen von Werkzeugen dürfen sich ändern. Der Nutzer sieht danach in
  der Leiste „Claude hat … aktualisiert“. Auch Sammel-Updates teilen sich so: Updates ohne neue
  Rechte sofort, der Rest in einer Anfrage. Ab Saalburg 202612202249 unterbricht ein solches
  Update keine App, die der Nutzer gerade benutzt: Der Wechsel wartet, bis sie geschlossen oder
  10 s nicht zu sehen ist oder der Nutzer „neu starten“ klickt (Abschnitt 8).
- **Am Bildschirm oder auf dem iPhone**: neue Apps und Updates mit neuen Rechten aus dem
  öffentlichen Katalog. Die Anfrage zeigt App, Herausgeber, Version und Rechte (bei Updates
  den Unterschied) und verfällt nach 5 Minuten; die erste Antwort gilt.
- **Nur am Bildschirm**: Pakete, die nicht so im öffentlichen Katalog stehen (eigene, private
  und Testpakete, Kataloge anderer Herausgeber), Test-Laufzeiten, Rechte und Einstellungen.

Für Apps heißt das: Ein Update, das ein Recht dazunimmt, wartet, bis der Nutzer es bestätigt –
neue Rechte nur, wenn sie wirklich gebraucht werden, und im Store-Text sagen, wofür.

---

## 13. Mindestversion (`saalburg = JJJJMMTTHHMM`, UTC)

Braucht eine App eine Fähigkeit aus der Tabelle, setzt sie `saalburg` auf die Version, mit der
diese Fähigkeit kam. Ältere Systeme zeigen dann „Braucht Saalburg vom …“ und installieren erst
nach dem Update.

| Version | Neu für Apps |
|---|---|
| 202611191237 | Grundstand für Updates übers Netz: Sandbox, App-Verwaltung, Store, Web-Apps, Verbindungen, Ton, Drucken |
| 202611191904 | Dateidienst und Dateien-App, `Dokumente` je App |
| 202611200024 | USB-Sticks, Papierkorb, Hochladen in Web-Apps |
| 202611201315 | Einfrieren und Auslagern, `hintergrund`, Sitzung über Neustarts, SIGTERM mit 12 s |
| 202611201726 | Ladeanzeige, Ping/Pong-Anzeige „reagiert nicht“ |
| 202611211743 | Store-Seite: `kategorie`, `saalburg`, Store-Texte und -Bilder |
| 202611212155 | Ton über USB-Lautsprecher |
| 202611212226 | DNS und Ton bleiben nach Netz- und Gerätewechseln in laufenden Apps gültig |
| 202611220151 | Web-Apps dunkel (`--force-dark-mode`) |
| 202611221801 | Saalburg-Aussehen (`aussehen.css`/`.js`), Web-Zoom nach Schriftgröße, Zwischenablage mit `image/png` |
| 202611221956 | Wählbare Schriften (`--saalburg-schrift-fest`/`-text`, fontconfig), app.conf `angleichen = ja\|nein` |
| 202611222058 | Web-Zoom als Seitenzoom statt erzwungenem Geräte-Faktor (Fenster nicht mehr abgeschnitten, `devicePixelRatio` folgt dem Zoom) |
| 202611230126 | App-Lücken: Dienst der Oberfläche (Öffnen, Speichern, Meldungen, Drucken mit `drucken = ja`), eigenes `/tmp`, `SAALBURG_APP_SOCKET`, Wayland: Vollbild, Minimieren, Viewporter, Fractional Scale, Pointer-Constraints, Relative-Pointer, Cursor-Shape, Idle-Inhibit |
| 202611230257 | Entfernen auf der Store-Seite (Wahl: Daten behalten oder `$HOME` mitlöschen; laufende App wird vorher wie beim Schließen beendet), Strg+I in der Übersicht öffnet die Store-Seite einer App |
| 202611231526 | Fernzugriff (`fernzugriff`, `fernzugriff_sicher`, `$SAALBURG_FERN_SOCKET`, Abschnitt 16), begrenztes Netz (`netz_ziele`, `netzwerk = lan:…`), Netzlaufwerke (`netzlaufwerk`), Testplatz (Abschnitt 15) |
| 202611231841 | Mitgelieferter Browser (Tabs, eigene Sandbox und Richtlinien, Kennung `browser` reserviert); Wayland: Tastaturfokus wird mit dem ersten Bild eines Fensters noch einmal gemeldet; Chromium-Oberfläche und Accept-Language deutsch (Browser und Web-Apps) |
| 202611240808 | Aussehen für native Apps (`/daten/system/aussehen/saalburg.conf`, Vorgaben in `/usr/lib/osproto/aussehen/`, Abschnitt 5; neue CSS-Variablen `--saalburg-akzent-text`, `-auswahl`, `-info`, `-abstand`, `-rundung`); Testplatz: Testpaket unter `/daten/apps/<kennung>/aktuell` (Katalog-Pfade laufen); Browser: Google-Suche, Übersetzen auf Anfrage, Systemtitelleiste |
| 202611241046 | DNS über Quad9 (Schutz vor Schadseiten, Standard an; lokale Namen lösen nicht mehr auf, Abschnitt 7); Netzlaufwerke mit Rechnernamen; linux-dmabuf Version 4 mit Rückmeldung (native Apps mit `gpu = ja` finden die GPU über Mesa/EGL auf Wayland), `gpu` gibt nur die Render-Knoten frei; Browser ohne Safe Browsing und ohne Netz im Hintergrund; Store-Beschreibung bis 1200 Zeichen statt Bytes (Umlaute zählen einfach) |
| 202611241934 | Dialoge (`xdg_toplevel.set_parent`, xdg-foreign v1/v2) auf dem Platz ihres Elternfensters mit Fokus, GTK-Dateidialog der Web-Apps deutsch; Bildschirmfotos: jedes Foto ein neues Ablage-Angebot, andere Typen als `image/png`/Text liefern nichts; Testplatz: Test-Apps dürfen melden und (mit `drucken = ja`) drucken; Drucken: PDF/PNG für Drucker ohne diese Formate eingesperrt in JPEG-Seiten umgewandelt, ipps:// wenn der Drucker TLS verlangt |
| 202611251640 | Steuerung durch Claude in drei Stufen (nein / bei Bedarf / ja), Voreinstellung „bei Bedarf“: Claude fordert mit Begründung an (`steuerung_anfordern`, `app steuerung anfordern`), der Nutzer bestätigt am Bildschirm; Web-Apps und Browser laufen im Alltag ohne DevTools-Pipe (`navigator.webdriver = false`) und starten für die Steuerung mit Pipe neu (Profil und Tabs bleiben); Ende durch Rückgabe, nach 10 min ohne Befehl oder durch den Nutzer (Leiste, Windows-Taste+Esc); eigener MCP-Server bei Bedarf erst mit der Freigabe |
| 202611251957 | Weitere Hardware: AMD-Grafik (amdgpu, Mesa radeonsi) nutzbar wie Intel; ohne passenden Grafiktreiber läuft die Oberfläche über das Bild der Firmware (simpledrm) ohne GPU – dann gibt es keinen Render-Knoten, Apps mit `gpu = ja` zeichnen per Software. Bildschirmauflösung kann je Gerät abweichen |
| 202611261345 | Läufer-Apps: app.conf `laeufer = ja` (nur `art = terminal`, ohne Steuerung, Verbindung, Fernzugriff, Ordner, Netzlaufwerk): läuft ohne Fenster nur, solange der Nutzer sie am Bildschirm freigibt (1/4/8 h, bis Zeitpunkt, unbegrenzt); Zustand `/run/laeufer/<kennung>/zustand` (Freigabe, Pause bei Nutzung, VMs/Kerne/RAM), Tokens `/daten/system/laeufer/<kennung>/token-*`, Rückmeldung `$XDG_RUNTIME_DIR/laeufer.status`; System: `mtools` (Abschnitt 18) |
| 202611260908 | Virtuelle Maschinen: QEMU (`qemu-system-x86_64`, `qemu-img`, SeaBIOS, OVMF) im System, KVM im Kernel (Intel VT-x, AMD-V); app.conf `kvm = ja` (aus, bis der Nutzer es einschaltet: Gruppe `kvm`, `/dev/kvm`); Apps mit `kvm = ja` haben Netz nur ins Internet, nie ins LAN (Abschnitt 17); QEMU im System nur bis 202612031701 |
| 202611261611 | Wayland: Eingaberegionen (`set_input_region`), schwebende Dialoge (weitere Fenster derselben Verbindung ohne Elternfenster und ohne xdg-decoration stehen in eigener Größe über ihrem Fenster, z. B. Wine-Meldungsfenster); app.conf `schliessen_frist` (Beenden zuerst per `xdg_toplevel.close`, `SIGTERM` erst nach der Frist, auch beim Ausschalten) |
| 202611261259 | Web-Apps und Browser: Passwörter, Cookies und Anmelde-Token verschlüsselt mit einem Schlüssel je App (Schlüsseldienst, `--password-store=gnome-libsecret`, `DBUS_SESSION_BUS_ADDRESS=unix:path=/run/schluessel/bus`); alte Profile werden beim Start ohne Datenverlust umgeschlüsselt (Abschnitt 10) |
| 202611262215 | Läufer-Apps (Abschnitt 18): bei Nutzung neue Wahl `nutzung = weiterarbeiten` (Vorgabe) – die App arbeitet weiter, nachrangig (`cpu.idle` gegenüber allem, I/O-Klasse idle), `pause` bleibt `nein`; neue Zustandszeilen `benutzung`, `prioritaet` und `kvm` (Recht „Virtuelle Maschinen“ jetzt an); Leiste „· niedrige Priorität“; die Karte warnt, wenn `/dev/kvm` fehlt (VT-x im BIOS/UEFI aus) |
| 202611270041 | Alle Apps (Web, Terminal, nativ) bekommen **zusammen höchstens N−1 Kerne** (`cpu.max` für die Gruppe `apps/`), Systemdienste haben Vorrang (`cpu.weight`); eine App allein kann die Oberfläche also nicht mehr aushungern. Eine Vollbild-App, die 5 s nicht antwortet, verliert das Vollbild (Leiste „reagiert nicht“ und Übersicht kommen zurück). Web-Apps live vom Stick: Chromium-Cache höchstens 100 MB (liegt dort im RAM und zählt zur Speichergrenze der App) |
| 202611270915 | Speichergrenze als Bereich (Abschnitt 4): app.conf `ram_mindestens`, `ram_empfehlung`, `ram_hoechstens` (`ram_max` = älterer Name der Empfehlung), den Wert wählt der Nutzer in den Einstellungen (Erhöhen sofort, auch für die laufende App) oder bestätigt ihn auf Anfrage (`app einstellung <kennung> ram <MB>`); `memory.high` 10 % (höchstens 128 MB) unter `memory.max`; eine App, die dort mit hohem Speicherdruck hängen bleibt, beendet Saalburg nach etwa 10 s (`SIGTERM`, 3 s später hart) und meldet es in der Leiste mit „neu starten“ und „Grenze erhöhen“ – ebenso ein Ende durch den Kernel (OOM) (Abschnitt 8) |
| 202611271810 | Werkzeug-Apps für Claude (Abschnitt 19): ohne Freigabe für Claude gesperrt (Dateien außer `app.conf` gehören der Gruppe claude ohne Gruppenrechte), jeder Lauf mit Grenzen (RAM wie die Speichergrenze der App, N−1 Kerne, 4096 Prozesse), `app einstellung <k> claude …` nur mit Dauer, Passung über `werkzeug/SYSTEM.txt` (`app werkzeuge`) |
| 202611271230 | Werkzeug-Apps für Claude (Abschnitt 19): Freigabe durch den Nutzer (auf Zeit, `app einstellung <k> claude …` als Anfrage mit Dialog), Befehle aus `bin/` im PATH von claude über einen Starter, jeder Start in eigenem cgroup-Bereich, Ablauf mit Ankündigung; `app werkzeuge`; Namen im Paket auch mit `@`; System: GNU coreutils, findutils, grep, sed statt der busybox-Befehle gleichen Namens, Schriften Liberation (auch unter `/usr/share/fonts/truetype/liberation`) |
| 202611261611 | Große Pakete und Werkzeuge (Abschnitt 19): komprimierte Pakete OSAPP2 (zstd, bis 2 GB, entpackt bis 4 GB, bis 100 000 Einträge; Saalburg entpackt bei der Installation und prüft das Ergebnis gegen die Signatur); app.conf `werkzeug = ja` (Werkzeug-App) und `werkzeuge = <kennung>[ =<version> \| >=<version>]` (Werkzeug einer anderen App nur lesen und ausführen, `$SAALBURG_WERKZEUG_<KENNUNG>`, Versionsbindung); `app installieren <app> <werkzeug> …`, `app packen --zstd`; System: `zstd` |
| 202611272346 | Hardware-Videodekodierung (VA-API) für Web-Apps und Browser mit Recht `gpu` (AMD radeonsi, Intel iHD), Rückfall auf Software ohne Treiber, Einstellung „Hardware-Videodekodierung“; YouTube ohne AV1, wenn die Grafikkarte nur VP9 kann; System: `libva`-Treiber `radeonsi`/`iHD`, `vainfo` (Abschnitte 5 und 10) |
| 202611301537 | „Nicht unterbrechen“ (Abschnitt 8): app.conf `unterbrechung_sperren`, `unterbrechung_datei` (Zustandsdatei 0/1/2), Dienst `BESCHAEFTIGT an\|aus` (`saalburg beschaeftigt`); solange gemeldet kein Einfrieren, kein Ende durch den Speicherwächter, keine System-Updates/Neustarts, Ausschalten mit Rückfrage, höchstens 12 h ab der letzten Meldung. Netzziele mit Art (Abschnitt 16): `netz_ziele = name:tcp+udp+broadcast` – UDP an das Ziel, UDP-Broadcast auf dessen Port ins Subnetz der Ziel-Adresse mit Antworten zurück |
| 202611301727 | „Nicht unterbrechen“ (Abschnitt 8): Zustandsdatei ohne Zeitgrenze (gilt, solange die App läuft und die Datei `2` sagt; 12 h nur noch für `BESCHAEFTIGT an`), in den Einstellungen abschaltbar (Apps & Rechte), Frühwarnung vor der Speichergrenze mit „Grenze erhöhen?“ |
| 202611301243 | Claude-Werkzeuge (Abschnitt 19): Freigabe für Claude unter Einstellungen → Claude → Werkzeuge (statt auf der Karte in Apps & Rechte), Store-Kategorie „Claude-Werkzeuge“ mit Hinweis „für Claude“; System-Updates mit Kernel-Konfiguration und Lizenztexten im Zweig `system` unter `quellen/<version>/` |
| 202611302023 | Wayland: Schattenfenster (weitere Fenster derselben Verbindung ohne Titel, die keine Eingaben nehmen oder nur Rand sind, z. B. JUCE-Schatten unter Wine) bekommen keinen Platz, keinen Fokus und werden nicht gezeichnet; Fenster mit Titel werden zuerst platziert (Abschnitt 5); Kamera (Abschnitte 3 und 4): Video4Linux und USB-Kameras (UVC) im Kernel; app.conf `kamera = ja` (aus, bis der Nutzer es einschaltet: Gruppe `kamera`, `/dev/video*` öffnen, lesen, ioctl; nie `/dev/media*`, nie Mikrofon; nur installierte Apps); Leiste „Kamera an“, solange eine App eine Kamera offen hat |
| 202612010806 | Testplatz: `beenden` beachtet `schliessen_frist` wie das Beenden in der Übersicht und meldet, wie und nach wie vielen Sekunden die App endete (Abschnitt 15) |
| 202612011732 | WLAN und Kabel mit fester Adresse nur für einzelne Ziele (Abschnitt 7): Netzziele über ein solches Kabel wie bisher; UDP-Broadcast eines Netzziels geht nur über den Anschluss, über den die Ziel-Adresse erreicht wird, auch wenn ein zweiter Anschluss (WLAN) im selben Subnetz liegt (Abschnitt 16) |
| 202612011939 | Bluetooth-Kopfhörer (Abschnitt 6): Ausgabe „bluetooth“ über `default` (bei `auto` vor allen anderen), nur Wiedergabe; Apps haben keinen Zugang zu Bluetooth; neue Loopback-Karte „Bluetooth“ in der Geräteliste |
| 202612012354 | Ton-Weiche (Abschnitt 6): Wechsel der Ausgabe (Nutzer, Kopfhörer, USB) wirkt sofort auch für laufende Apps; `snd_pcm_delay` auf `default` enthält die Verzögerung hinter der Weiche (Bluetooth: Codec und Kopfhörer), Chromium gleicht Bild und Ton damit ab; die Loopback-Karte heißt „Weiche“ |
| 202612020824 | Ton (Abschnitt 6): Abbrechen oder Pausieren einer App (ohne `snd_pcm_drain`) verwirft den Ton, der hinter `default` noch unterwegs ist, wenn keine andere App spielt – auch bei Bluetooth nur noch der Kopfhörer-Puffer |
| 202612021217 | Rechnername (Abschnitt 18): Zustandszeile `rechner` für Läufer-Apps; Testplatz (Abschnitt 15): Zeile `rechner: <name>` wählt den Rechner |
| 202612021906 | Testplatz (Abschnitt 15): Bote findet Aufträge auch, wenn die Issue-Liste von GitHub hinterherhinkt; Zustand des Boten unter Einrichtung; erledigte Issues schließt der Bote nach 24 h; Freischalten bis zu einem Zeitpunkt, unbegrenzt oder nur, wenn niemand am Rechner arbeitet |
| 202612031216 | Feste Kategorien (Abschnitt 2): app.conf `kategorie` ordnet Übersicht, Einstellungen → Apps & Rechte und App-Store (Büro, Kommunikation, Medien, Spiele, Werkstatt, Entwicklung, System, Claude-Werkzeuge; ohne oder unbekannt: „Sonstiges“); Sortierung wie ein Mensch (Groß/klein egal, Ä = A, ß = ss); Tippen in der Übersicht filtert; Apps & Rechte zeigt jede App als Zeile zum Aufklappen. Eine App braucht dafür keine Mindestversion |
| 202612031701 | **QEMU nicht mehr im System** (Abschnitt 17): `qemu-system-x86_64`, `qemu-img` und `/usr/share/qemu` fehlen; Apps fordern QEMU mit `werkzeuge = qemu` an (Werkzeug-App `qemu` im Katalog, Pfad `$SAALBURG_WERKZEUG_QEMU`, braucht `saalburg = 202611271230` oder neuer) – das geht auch auf älteren Systemen, dort statt des System-QEMU (die Werkzeug-App ist inzwischen aus dem Katalog genommen: Apps bringen QEMU selbst mit, Abschnitt 17). Recht `kvm`, `/dev/kvm` und das Netz nur ins Internet bleiben unverändert. System: `zip` und `unzip` (Info-ZIP) |
| 202612041146 | Rechenaufträge für Apps (Abschnitt 20): app.conf `auslagern = ja` (aus, bis der Nutzer es einschaltet; nur installierte Apps), Dienst der Oberfläche `RECHNEN_RECHNER`, `RECHNEN_STARTEN`, `RECHNEN_STATUS`, `RECHNEN_ABHOLEN`, `RECHNEN_ABBRECHEN` (Antwort `NICHT_VERFUEGBAR`, wenn es gerade nicht geht – dann rechnet die App selbst), Ergebnis nach `$HOME/auslagern/<nr>/`; Zeilen an den Dienst bis 8 KB; Python: `saalburg_dienst.rechner()`, `rechnen_starten()` …; Zig: `beispiele/saalburg_rechnen.zig` |
| 202612041014 | Fräsen-Sperre hält externe Arbeit an (Abschnitte 8, 15, 18): Läufer-Apps mit `sperre=ja` (keine Aufträge, laufende Arbeit anhalten), Testplatz nimmt keine Blöcke an und beendet laufende Test-Apps (Kommentar „wartet: Fräse läuft“, Freischaltung bleibt), Rechenaufträge angehalten; Leiste „Fräse läuft – … pausiert“ |
| 202612052325 | Laufzeiten (Abschnitt 21): `art = laufzeit`, Kennung `chromium` reserviert; Web-Apps und der Browser starten Chromium aus der Laufzeit (`$SAALBURG_LAUFZEIT_CHROMIUM`, Landlock nur für diese Version), solange sie fehlt aus dem System; app.conf `laufzeit = chromium >=<version>` (nur Web-Apps); App und Laufzeit in einem Dialog, Entfernen gesperrt, solange sie jemand nutzt; `app laufzeit`; GTK, gstreamer und ffmpeg nur noch über die Laufzeit (Abschnitt 11). Test-Laufzeit im Testplatz (Abschnitt 15): Testpaket mit `art = laufzeit` wird nach Bestätigung am Bildschirm zur Laufzeit aller Web-Apps, des Browsers und von Claude, gekennzeichnet, ohne Store-Updates; zurück per `entfernen`, Testplatz abschalten oder Neustart. Test-Apps starten auch mit installierter Laufzeit oder Werkzeug. |
| 202612062219 | **Chromium nicht mehr im System** (Abschnitt 21, „Ohne Chromium im System“): `/usr/bin/chromium` und `/usr/lib/chromium` fehlen, ebenso GTK, gstreamer und die ffmpeg-Bibliotheken (Abschnitt 11) – nur noch über die Laufzeit `chromium`. Das Update verlangt die Laufzeit und holt sie im selben Dialog; der Installations-Stick bringt sie mit (live nur lesend, beim Installieren/Aktualisieren eingerichtet). Ohne Laufzeit: Leiste „Chromium fehlt“, Web-Apps und Browser öffnen den Store bei der Laufzeit, `webfenster`/`chromium` von Claude melden es. Web-Apps brauchen dafür keine Mindestversion |
| 202612070829 | `zip`/`unzip` sind eigene Programme statt Info-ZIP (Abschnitt 11): dieselben gängigen Aufrufe und Ausgaben, verschlüsselte Archive und seltene Optionen gehen nicht mehr (Meldung, Rückgabe ≠ 0); unzip lehnt Einträge mit `..` ab, folgt beim Entpacken keinen symbolischen Links und entpackt höchstens 16 GiB je Aufruf (`SAALBURG_UNZIP_GRENZE`). Apps brauchen dafür keine Mindestversion |
| 202612071819 | Bestätigung von Installationen (Abschnitt 12): Updates aus dem öffentlichen Katalog ohne neue Rechte spielt Claude ohne Rückfrage ein (Leiste „Claude hat … aktualisiert“); neue Apps und Updates mit neuen Rechten bestätigt der Nutzer am Bildschirm oder auf einem gekoppelten Gerät (Fernzugriff, Seite `/freigaben`, verfällt nach 5 Minuten); eigene, private und Testpakete weiter nur am Bildschirm. Apps brauchen dafür keine Mindestversion |
| 202612072147 | Steuerung durch Claude ohne Neustart (Abschnitt 9): Web-Apps und Browser laufen bei „bei Bedarf“ und „ja“ immer mit DevTools-Pipe, ohne Freigabe gesperrt (`navigator.webdriver = false`); Freigabe und Ende ohne Neustart und ohne Neuladen, während der Steuerung `navigator.webdriver = true` auf allen Seiten (auch neuen Tabs); fällt die Browser-Steuerung aus, läuft die App weiter („Steuerung gestört“ bis zum neuen Öffnen). Apps brauchen dafür keine Mindestversion |
| 202612141209 | Farbige Emoji-Schrift Noto Color Emoji (Abschnitt 11): `fc-match emoji`, cairo/pango und Chromium zeigen Emoji farbig, die Oberfläche (Terminal, Seiten) ebenso; breite Emoji wie ✅ ⭐ zählen im Terminal zwei Zellen (wie `wcwidth`). Apps brauchen dafür keine Mindestversion |
| 202612141952 | Webansicht für native Apps (Abschnitt 22): app.conf `webansicht = ja` (nur `art = programm`; aus, bis der Nutzer es einschaltet; gilt sofort), Wayland-Schnittstelle `saalburg_webansicht_manager_v1`/`saalburg_webansicht_v1` (Abschnitt 5), Dienst `LINK_OEFFNEN` (Abschnitt 3), Baustein `beispiele/saalburg_webansicht.zig` |
| 202612142113 | Webansicht (Abschnitt 22): Ein Klick auf einen Link öffnet nichts, Saalburg kopiert die Adresse in die Zwischenablage („Link kopiert“ in der Leiste); `link_geklickt` geht weiter zur Information an die App. `LINK_OEFFNEN` nur noch auf ausdrücklichen Wunsch des Nutzers in der App. Apps brauchen dafür keine Mindestversion |
| 202612150012 | Feste Kategorie `Einkaufen` (Abschnitt 2) für Online-Shops, Marktplätze und Bestellungen, zwischen Medien und Spiele in Übersicht, Einstellungen → Apps & Rechte und App-Store. Apps brauchen dafür keine Mindestversion (ältere Systeme: „Sonstiges“) |
| 202612151016 | Steuerung bei Bedarf (Abschnitt 9): Ende ohne Befehl je App einstellbar (Einstellungen → Apps & Rechte: 10 min Voreinstellung, 30 min, 1 h, 4 h, bis zur Rückgabe – dann Sicherheitsnetz nach 8 h ohne Befehl); nur der Nutzer am Bildschirm. Apps brauchen dafür keine Mindestversion |
| 202612151637 | Web-Apps und Browser ohne Warnleiste „nicht unterstütztes Befehlszeilen-Flag“ (Abschnitt 9); `navigator.webdriver` ohne Freigabe weiter `false`. Apps brauchen dafür keine Mindestversion |
| 202612151746 | Web-Apps: Hinweise des Herausgebers für Claude (`claude_hinweise.txt` im Paket, Abschnitt 9) in den Anweisungen der Browser-Steuerung und in der Antwort auf `steuerung_anfordern`; zuletzt offene Seite ohne Anmelde-/2FA-/Einmal-Adressen (Abschnitt 10); Testplatz: Passwort-/Code-Felder genauer erkannt, Ablehnung nennt das Merkmal (Abschnitt 15). Keine Mindestversion nötig |
| 202612170915 | Web-Apps: Neue Tabs (`target="_blank"`, Strg-/Umschalt-/Mittelklick, `window.open` ohne Fenstermerkmale) öffnen im App-Fenster statt in einem Browserfenster mit Tabs (Zurück geht; Erweiterung „im App-Fenster“, nur Recht `webNavigation`); Popups mit Fenstermerkmalen behalten `window.opener` und schweben mit Rahmen und Kopfzeile über dem App-Fenster, ohne andere Fenster zu verdrängen; zu große Popups werden eingepasst (Abschnitte 5 und 10). Apps brauchen dafür keine Mindestversion |
| 202612171102 | Schriften: gängige Windows- und Mac-Schriften (Segoe UI, Calibri, Helvetica Neue …, Consolas, Menlo …, Cambria, Georgia) werden durch die gewählte Fließtext- bzw. feste Schrift oder DejaVu Serif ersetzt und von Chromium angenommen; Seiten, die nur solche Namen nennen, erscheinen nicht mehr in einer Serifenschrift (Abschnitt 10). Apps brauchen dafür keine Mindestversion |
| 202612171348 | Schriften: Chromium (Web-Apps, Browser) nimmt die Schriftwahl für Text ohne Schriftangabe und `sans-serif` (Fließtext-Schrift), `monospace` (feste Schrift) und `serif` (Liberation Serif bzw. Fließtext mit Serifen), ab dem nächsten Start; eine in Chromium selbst eingestellte Schrift bleibt (Abschnitt 10). Apps brauchen dafür keine Mindestversion |
| 202612191946 | App-Dienst (Abschnitt 8): app.conf `dienst = <befehl>` läuft dauerhaft ohne Fenster, ab der Installation und bei jedem Hochfahren, nie eingefroren, Neustart nach Absturz, anzuhalten in den Einstellungen (Liste „Dienste“); `SAALBURG_APP_DIENST=1`; Claude und Fernzugriff erreichen ihn über `$SAALBURG_APP_SOCKET`/`$SAALBURG_FERN_SOCKET`. Netz (Abschnitte 7 und 16): `netz_eingang` (Verbindungen aus dem Heimnetz auf einen Port, nur private IPv4-Quellen) und `netz_internet` (Internet nur zu benannten Diensten über Saalburgs Proxy, nur TLS) |
| 202612202033 | Apps mit `netzwerk = ja` dürfen nicht lauschen; Eingehendes nur über `netz_eingang` (Abschnitte 4, 7 und 16): `bind` an einen festen TCP-Port scheitert mit `EACCES` (Port 0 geht), eingehende Verbindungen und Datagramme aus dem Netz an Sockets der App verwirft Saalburg (IPv4 und IPv6, TCP und UDP; Antworten auf eigene Verbindungen und `lo` bleiben); 8443, 47800, 47801 nie als zufälliger Port. Apps brauchen dafür keine Mindestversion – wer lauscht, stellt auf `netz_eingang` um (`saalburg = 202612191946`) |
| 202612202249 | Update einer laufenden App (Abschnitt 8): Fenster und Dienst der alten Fassung enden wie beim Entfernen, dann startet der Dienst der neuen Fassung, danach öffnet das Fenster auf demselben Platz (auch aus der wiederhergestellten Sitzung); Updates ohne Rückfrage warten, solange die App benutzt wird (Leiste „neu starten“); Web-Apps nur bei Änderungen, die beim Start gelten; Läufer-Apps starten mit der neuen Fassung neu (Abschnitt 18). `netz_eingang`: `SAALBURG_HEIMNETZ_ADRESSE` und `$XDG_RUNTIME_DIR/heimnetz-adresse` (Abschnitt 16). Installationsdialog bricht lange Zeilen um statt sie abzuschneiden. Apps brauchen dafür keine Mindestversion; wer die Heimnetz-Adresse braucht, setzt `saalburg = 202612202249` oder kommt ohne sie aus |
| 202612211731 | Testplatz (Abschnitt 15): Test-Apps mit `netz_internet` bekommen denselben Proxy mit derselben Namensliste wie eine echte Installation; `netz_eingang` gilt dort nicht, die Antwort auf `installieren` sagt es. Update einer laufenden App (Abschnitt 8): Zeit zum Speichern `schliessen_frist`, ohne Angabe 10 s (Entfernen unverändert); Fenster, die nur in der Übersicht lagen, öffnen wieder dort. Bestätigungsdialog: „Bestätigen“ wirkt in geblätterten Dialogen erst, wenn das Ende zu sehen war. Fernzugriff (Abschnitt 16): Adressen im Heimnetz statt Raumadressen, Kopplung und Zertifikat über Neustarts stabil. Apps brauchen dafür keine Mindestversion |
| 202612212043 | Fernzugriff (Abschnitt 16): Anmeldung des Geräts und Cookies der Apps mit `SameSite=Lax` (vorher `Strict`; nach der Zertifikatswarnung oder einem Link aus einer anderen App stand „nicht gekoppelt“ bis zum Neuladen); POST/PUT/DELETE … nur von der eigenen Seite, auch nicht ohne `Origin`/`Sec-Fetch-Site`; Zertifizierungsstelle des Fernzugriffs nur für private Adressen (Namensbeschränkung), Profil zum Installieren auf dem iPhone. Apps brauchen dafür keine Mindestversion; wer auf GET etwas ändert, stellt auf POST um |
| 202612222018 | Terminal (Abschnitt 2, Terminal-Apps): Einfügen mit Bracketed Paste nur noch mit Klammern, solange das Programm zeichenweise liest; ein stehen gebliebener Modus 2004 bringt Programmen im Zeilenmodus keine `ESC[200~`/`ESC[201~` mehr. Apps brauchen dafür keine Mindestversion |
| 202612222018 | Links aus Apps (Abschnitte 3 und 10): `xdg-open` und `saalburg link <URL>` (Dienst `LINK`, Python `saalburg_dienst.link`) zeigen eine `http(s)`-Adresse in der Leiste, ein Klick des Nutzers öffnet sie im Browser von Saalburg; hat die App die Tastatur, liegt sie auch in der Zwischenablage. Kein Browser in der Sandbox der App; andere Ziele lehnt `xdg-open` ab (Rückgabe 3). Wer `saalburg link` direkt nutzt, setzt `saalburg = 202612222018`; `xdg-open` braucht keine Mindestversion |
| 202612222018 | Testplatz (Abschnitt 15): `mcp`-Antworten bis 6000 Byte statt still verworfen über 2 KB – bei Web-Test-Apps liefert `mcp tools/list` jetzt die Werkzeuge der Browser-Steuerung. Apps brauchen dafür keine Mindestversion |
| 202612222018 | Ton (Abschnitt 6): Programme mit eigener glibc und alsa-lib spielen über `default` mit Verzögerung und Stoppen wie alle (Standardgerät als libc-unabhängiges Modul, Pfad fest in `/etc/asound.conf`); der Behelf mit `~/.asoundrc` auf `saalburg_laut` ist nicht mehr nötig. Apps brauchen dafür keine Mindestversion; wer den Behelf weglässt, setzt `saalburg = 202612222018` |
| 202612222018 | Lebenszyklus (Abschnitt 8): Der App-Eintrag in der Übersicht holt ein vorhandenes, nicht sichtbares Fenster der App zurück, statt eine zweite Instanz zu starten; vor jedem neuen Prozess einer eingefrorenen App taut Saalburg sie auf (vorher fror ein zweiter Start einer Web-App, deren Fenster nur in der Übersicht lag, sofort mit ein – „startet …“ ohne Ende). Hängt eine App beim Start oder antwortet ein sichtbares Fenster 10 s nicht auf den Ping: „reagiert nicht“ mit „App neu starten“. Apps brauchen dafür keine Mindestversion |
| 202612231849 | Web-Apps (Abschnitt 9): neues Werkzeug `datei_anhaengen` der Browser-Steuerung – Claude legt eine Datei aus den Dokumenten der App in ein Dateifeld der Seite (nur mit dem Schalter „Dokumente“). Apps brauchen dafür keine Mindestversion |
| 202612240615 | Schlüsseldienst für Programme mit eigenem Chromium (Abschnitt 10): app.conf `schluesseldienst = ja` (nur `art = programm`, steht im Installationsdialog) gibt `DBUS_SESSION_BUS_ADDRESS` und ein eigenes Geheimnis für `--password-store=gnome-libsecret`; Umzug alter Profile mit `/usr/lib/osproto/chromium-profil schluessel <profil>`. `/run/schluessel` ist nur noch für Web-Apps und Programme mit dieser Angabe erreichbar. Test-Apps: Entfernen mit Daten löscht auch ihr Geheimnis. Wer die Angabe nutzt, setzt `saalburg = 202612240615` · Lebenszyklus (Abschnitt 8): Beenden und gleich wieder öffnen klappt auch, solange Claude mit der App verbunden ist (der MCP-Server hält sie nicht mehr offen, ein neuer Start wartet auf das Ende der vorigen Instanz); MCP-Server der alten Fassung enden beim Update; ein Start ohne Fenster hinterlässt eine Meldung mit „neu starten“. Endet ein MCP-Server bei „bei Bedarf“ mehrmals kurz nacheinander, verbindet sich Claude mit wachsendem Abstand und nach dem vierten Mal binnen einer Minute nicht mehr von selbst neu. Apps brauchen dafür keine Mindestversion · `unzip` meldet abgeschnittene Archive als Fehler (Rückgabe 2) |
| 202612302031 | Rechenaufträge auf der Grafikkarte (Abschnitt 20): `"gpu": true` in `RECHNEN_STARTEN`, `gpu` in `RECHNEN_RECHNER`; aus, bis der Nutzer „Grafikkarte für Aufträge“ auf dem anderen Rechner einschaltet |
| 202701012234 | Modelle einer Werkzeug-App (Abschnitt 19): app.conf `modelle = …` und `modelle.conf`; Saalburg lädt große Dateien auf Wunsch einmal je Rechner, `MODELLE`, `MODELL_LADEN`, `MODELL_ABBRECHEN`, `$SAALBURG_WERKZEUG_<KENNUNG>_DATEN` |
| 202701021517 | Test-Apps (Testplatz) dürfen Modelle einer Werkzeug-App anfordern (Abschnitt 19); `saalburg_dienst.py`: `rechnen_starten(…, werkzeuge=, modelle=)`, `modelle()`, `modell_laden()`. KI in eigenen Apps: Abschnitt 23. Apps brauchen dafür keine Mindestversion, außer sie nutzen die neuen Python-Funktionen |
| 202701021619 | Testplatz: Test-Apps mit `auslagern = ja` dürfen Rechenaufträge geben, wenn der Nutzer „Test-Apps dürfen auslagern“ einschaltet (Abschnitt 20). Apps brauchen dafür keine Mindestversion |
| 202701021823 | Apps können `/run/sperre/stand` in ihrer Sandbox lesen (Abschnitt 8). Wer damit entscheidet, ob er rechnet, setzt diese Version |
| 202701022028 | Rechenaufträge: nach `RECHNEN_ABBRECHEN` kommt das Teilergebnis zurück (Abschnitt 20; zählt auf dem rechnenden Rechner). Testplatz: `ton` erkennt auch Ton aus Nebenfäden. Apps brauchen dafür keine Mindestversion |

---

## 14. Checkliste: eine App, die sich gut einfügt

- [ ] Kennung aus Kleinbuchstaben, Ziffern, Bindestrich; `version` bei jeder Änderung erhöht.
- [ ] Nur die Rechte, die nötig sind (`netzwerk`, `gpu`, `ton`, `drucken`, `ordner`, `hintergrund`).
- [ ] Verbindungen annehmen nur über `netz_eingang`, nicht mit `netzwerk = ja` (Abschnitt 7).
- [ ] Läuft unter musl, ohne glibc, ohne X11, ohne D-Bus und ohne Tondienst.
- [ ] Schreibt nur nach `$HOME`, `$TMPDIR` und `$XDG_RUNTIME_DIR`. Was der Nutzer sehen oder
      weitergeben soll, kommt nach `$HOME/Dokumente`; Öffnen/Speichern woanders über
      `saalburg oeffnen|speichern`.
- [ ] Nimmt jede Fenstergröße an, die `configure` vorgibt, und blockiert die
      Ereignisschleife nie lange (Ping/Pong).
- [ ] Speichert auf `SIGTERM` und `xdg_toplevel.close` binnen weniger Sekunden und stellt den
      Stand beim Start wieder her.
- [ ] Übersteht Einfrieren, Auftauen und Netzwechsel; öffnet ALSA `default` nach einem Fehler
      neu.
- [ ] Ton über ALSA `default`, nie über feste Hardware-Geräte.
- [ ] Web-Apps: `aussehen.css` nur mit `var(--saalburg-…)`.
- [ ] Native Apps: Grundflächen, Text, Rahmen, Akzent, Schrift und Größe aus
      `saalburg.conf` (Abschnitt 5, „Aussehen für native Apps“), mit Ausweichwerten; eigene
      Farben nur für Inhalte.
- [ ] Was Claude tun können soll, ist ein MCP-Werkzeug (`verbindung`, `steuerung = claude`);
      gefährliche Schritte fragen in der App selbst nach. Der MCP-Server spricht mit der
      laufenden App über `$SAALBURG_APP_SOCKET` und meldet, wenn sie nicht läuft.
- [ ] Fernzugriff nur über `$SAALBURG_FERN_SOCKET`, relative Links, Steuerfunktionen in
      `fernzugriff_sicher`; LAN-Ziele über `netz_ziele`, nie eine Adresse raten (Abschnitt 16).
- [ ] Große Werkzeuge per `entpacken.conf` ins Paket, nicht in `$HOME` entpacken; ein Werkzeug
      einer anderen App über `werkzeuge = …` nutzen statt es mitzubringen (Abschnitt 19).
- [ ] KI über die Werkzeug-App `ki` statt mit eigenem Rechenkern; ohne AMD-Karte über einen
      gekoppelten Rechner (Abschnitt 23).
- [ ] Store-Text und Bilder ohne private Daten; mit `saalburg-test` getestet, bei Bedarf auch auf dem
      Testplatz (Abschnitt 15).

---

## 15. Testplatz: auf dem echten Rechner testen

Zusätzlich zur QEMU-Umgebung (`saalburg-test`) kann ein App-Chat seine App auf dem echten
Rechner testen, in einem Fenster mit gelb-schwarzem TEST-Rahmen. Das geht nur, solange der
Eigentümer den Testplatz am Bildschirm freigeschaltet hat (1, 4 oder 8 Stunden, bis zu einem
Zeitpunkt wie „Mo 07:00“ oder unbegrenzt; die Leiste zeigt „TESTPLATZ h:mm“, „TESTPLATZ bis …“
bzw. „TESTPLATZ ∞“). Sonst lehnt Saalburg jeden Auftrag ab. Nach einem Neustart ist er immer aus;
freischalten kann nur der Eigentümer am Bildschirm, nie ein Chat.

**Ablauf**
1. Im Pull Request dieses Repos `/testplatz` kommentieren, bei mehreren geänderten Apps
   `/testplatz <kennung>`. Der Ablauf „Testpaket“ baut `apps/<kennung>/` aus dem PR, signiert
   mit dem **Testschlüssel** und antwortet mit einer Zeile
   `paket kennung=<k> pr=<n> sha256=<…>`. Angenommen werden nur Kommentare des
   Eigentümer-Kontos und nur PRs aus diesem Repo.
2. Im privaten Repo `timelesstalesclassics/saalburg-test` ein Issue mit dem Label
   `testplatz` anlegen (Titel „Testplatz: <kennung> – saalburg-katalog PR #<n>“) und einen
   Auftragsblock als Codeblock mit der Sprache `testplatz` schreiben, als Text des Issues oder
   als Kommentar. Jeder Block läuft genau einmal. Alle Blöcke eines Issues laufen auf demselben
   Rechner; hat der Nutzer mehrere, wählt eine eigene Zeile `rechner: <name>` im Text des
   Issues einen bestimmten (ohne Zeile: der erste freie; der übernehmende Rechner meldet sich
   mit „Testplatz: übernommen von …“).
3. Nach einigen Sekunden antwortet der Testplatz als Kommentar: je Befehl `ok` oder `FEHLER: …`,
   Messwerte, gefilterte Protokolle; Fotos als PNG im Zweig `testplatz-ergebnisse`, verlinkt.

**Wartende Aufträge.** Der Eigentümer kann wählen „nur wenn ich nicht am Rechner bin“. Dann
beginnen Blöcke mit `starten`, `neu-laden`, `warten-auf-fenster`, `foto`, `klicken`, `ziehen`,
`rad`, `tippen`, `taste` oder `mcp tools/call` erst nach 5 Minuten ohne Eingabe am Rechner (und
ohne Ton einer App); andere Blöcke laufen sofort. Ein wartender Block bekommt einmal den Kommentar
„wartet, bis der Rechner frei ist“ und startet dann von selbst – nicht neu stellen. Ein Block, der
schon läuft, läuft weiter (tippt der Eigentümer dann ins Testfenster, greift der Sichtschutz).

**Fräse läuft** (ab Saalburg 202612041014): Meldet eine App auf dem Rechner „nicht unterbrechen“
(Abschnitt 8), nimmt der Testplatz keine Blöcke an und beendet laufende Test-Apps; ein Block, der
gerade läuft, bricht vor dem nächsten Befehl ab („Fräse läuft – Rest übersprungen“). Das Issue
bekommt einmal den Kommentar „wartet: Fräse läuft“; die Freischaltung bleibt, und nach der Fräse
starten die offenen Blöcke von selbst – nicht neu stellen. Eine Test-App muss danach mit
`starten` neu gestartet werden (ihr Zustand ist weg).

**Aufräumen.** Sind alle Blöcke eines Issues beantwortet und kam 24 Stunden lang nichts Neues
dazu, schließt der Testplatz das Issue mit dem Kommentar „alle Aufträge beantwortet …
geschlossen“. Für weitere Tests das Issue wieder öffnen und einen neuen Block schreiben oder
ein neues Issue anlegen. Spät freigegebene (geschwärzte) Fotos kommen auch in geschlossene
Issues.

**Verzögerte Issue-Liste.** Der Testplatz findet neue Issues auch, wenn GitHubs Liste der Issues
hinterherhinkt (er fragt neue Nummern einzeln ab, etwa alle 30 s). Kommt trotzdem keine Antwort,
ist der Testplatz aus oder der Rechner wartet (siehe oben).

Beispiel:

````
```testplatz
paket kennung=youtube pr=12 sha256=<aus dem PR-Kommentar>
installieren
starten
foto start
klicken 640 400
tippen Suchbegriff
taste Enter
warten 2
foto ergebnis
messwerte
protokoll 100
beenden
```
````

**Befehle** (höchstens 60 je Block, zusammen höchstens 3 Minuten):

| Befehl | Wirkung |
|---|---|
| `paket kennung=<k> pr=<n> [sha256=<hex>]` | welche App, Quelle Katalog-PR; zuerst |
| `paket kennung=<k> quelle=privat release=<tag> [sha256=<hex>]` | Quelle: privates Testpaket (siehe unten) |
| `installieren` | Testpaket prüfen (Testsignatur, Prüfsumme) und in den Testplatz legen |
| `starten`, `beenden`, `neu-laden`, `warten-auf-fenster` | Lebenszyklus; `starten` wartet aufs Fenster |
| `beenden` (ab Saalburg 202612010806) | wie Entf in der Übersicht: Fenster schließen, `schliessen_frist` abwarten (ohne Frist 3 s), dann `SIGTERM`, 3 s später hart; Antwort `ok beendet nach N s`, `ok nach SIGTERM beendet nach N s (Frist F s abgelaufen)`, `ok hart beendet nach N s (cgroup.kill)` oder `ok lief nicht` |
| `entfernen [daten]` | Test-App entfernen, mit `daten` auch ihre Testdaten |
| `warten <s>` | höchstens 30 s |
| `foto [name]` | Bild **nur des Testfensters** (ohne Rahmen, ohne Rest des Bildschirms) |
| `klicken <x> <y> [rechts\|doppelt\|mitte]`, `ziehen <x1> <y1> <x2> <y2>`, `rad <x> <y> <n>` | Maus, Koordinaten im Testfenster |
| `tippen <text>`, `taste <Name>` | Tastatur (deutsche Belegung); Namen: Enter, Tab, Esc, Rueck, Entf, Links/Rechts/Hoch/Runter, Pos1, Ende, BildAuf/BildAb, Leer, F1–F12, Buchstaben, mit `Strg+`, `Umschalt+`, `Alt+` |
| `protokoll [zeilen]` | stdout/stderr der App (`$HOME/testplatz.log`), bei Web-Apps `chromium.log`, dazu `verbindung.log`; gefiltert |
| `messwerte` | RAM, Spitze, Prozesse, CPU, Fenstergröße, Bilder je Sekunde |
| `ton` | spielt die App gerade Ton ab? |
| `mcp <methode> [json]` | an den MCP-Server der App (`tools/list`, `tools/call`, `resources/…`); Web-Apps: die Browser-Steuerung. Gleiche Schutzregeln wie `foto`/Eingaben/`protokoll` (unten) |
| `laufzeit` (ab 202612052325, siehe „Test-Laufzeit“ unten) | ohne `paket`: je Laufzeit (chromium) aktuelle/vorige Version, Test-Laufzeit, Chromium des Systems (ab 202612062219: „fehlt“), Passung zum System, Prozesse je Version und Nutzer mit Art (`--type=`), Grafik-/Video-Bibliotheken des GPU-Prozesses (Mesa, libva, VA-Treiber; nur Pfade unter `/usr` und `/daten/apps`), Merkmale des Hauptprozesses |

Eingaben gehen nur an das Testfenster, nie an andere Fenster; Systemkürzel (Windows-Taste)
gibt es nicht.

**Die Test-App** läuft getrennt von echten Apps: eigene Kennung (UID ab 30000), Daten unter
`/daten/testplatz/daten/<kennung>` statt `/daten/appdaten`, keine `ordner =`, kein Dateidienst,
nicht in der Übersicht. Rechte genau wie die `app.conf` verlangt (Netz, GPU, Ton, Drucken). Web-Apps
bekommen die Browser-Steuerung immer (nur der Testplatz verbindet sich).
**Dienst der Oberfläche** (`$SAALBURG_DIENST`, ab Saalburg 202611241934): `MELDEN` erscheint in der
Leiste als „TEST <Name>: …“. `DRUCKEN` geht mit `drucken = ja`; der Bestätigungsdialog heißt
„TEST: <Name> möchte drucken“, bestätigen kann nur der Nutzer am Bildschirm (Antwort `OK`,
`ABBRUCH` oder `FEHLER …` wie bei echten Apps). `OEFFNEN` und `SPEICHERN` antworten
`FEHLER auf dem Testplatz nicht verfügbar`. `MODELLE`, `MODELL_LADEN` und `MODELL_ABBRECHEN` gehen ab
Saalburg 202701021517 wie bei echten Apps (Abschnitt 19), `RECHNEN_*` ab 202701021619 mit dem
Schalter „Test-Apps dürfen auslagern“ (Abschnitt 20). Vor 202611241934 bekam jede Anfrage einer Test-App
`FEHLER Nur für Apps in der Sandbox`.
**Pfade wie bei echter Installation** (ab Saalburg 202611240808): Das Testpaket liegt auf dem
Rechner unter `/daten/testplatz/apps/<kennung>`, erscheint für die Test-App und ihren MCP-Server
aber unter `/daten/apps/<kennung>/aktuell` (nur lesbar). Eine `app.conf` mit absoluten Pfaden
wie im Katalog (`start = exec /daten/apps/<kennung>/aktuell/<datei>`, ebenso `verbindung`) läuft
damit unverändert. Andere installierte Apps sieht die Test-App dort nicht; ist dieselbe Kennung
echt installiert, sieht sie nur ihr Testpaket, die echte Installation bleibt unberührt. Vorher
fand die Test-App solche Pfade nicht („not found“).

**Netz der Test-App** (`netzwerk = ja`): eigener Netz-Namensraum.
- `127.0.0.1`/`::1` sind die eigene Schleife der App: Ein Server der App auf 127.0.0.1 (z. B.
  WebDriver einer eingebauten Browser-Engine) ist für die App und ihren MCP-Server erreichbar,
  für niemanden sonst. Dienste des Rechners (SSH …) sind von dort nicht zu erreichen – weder
  über 127.0.0.1 noch über seine LAN-Adresse.
- Nach außen nur **Internet** (IPv4, NAT). LAN, private, Link-lokale und Multicast-Adressen
  sind gesperrt. Namensauflösung geht über die DNS-Server des Rechners aus
  `/run/netz/resolv.conf` (Quad9 oder die des Netzes; nur Port 53 an genau diesen Adressen).
- Ohne `netzwerk = ja`: nur die eigene Schleife, kein Weg nach außen – außer mit `netz_internet`.
- **`netz_internet`** (ab 202612211731): wie bei einer echten Installation (Abschnitt 16) – derselbe
  Proxy (`HTTPS_PROXY`/`https_proxy`) mit derselben Namensliste und denselben Regeln (nur `CONNECT`
  zu den genannten Namen, TLS mit passendem SNI, nur öffentliche Ziele), sonst nichts: kein DNS,
  kein direktes Internet, kein LAN. Vorher bekam eine Test-App damit gar kein Netz. So lässt sich
  der Weg über den Proxy zu einem echten Dienst vor einer Veröffentlichung auf dem echten Rechner
  prüfen.
- **`netz_eingang`** gilt auf dem Testplatz **nicht**: kein Eingang aus dem Heimnetz, kein Port,
  keine `SAALBURG_HEIMNETZ_ADRESSE`. Testpakete sind nicht geprüft, ihre Fotos und Protokolle gehen
  hinaus, und ein Port gehört höchstens einer App – Daten echter Geräte kämen sonst in eine
  ungeprüfte App, und sie könnte einer installierten App den Port wegnehmen. Den Eingang prüft man
  mit saalburg-test (QEMU) und nach der Installation.
- LAN-Ziele (`netz_ziele`, `netzwerk = lan:…`), Netzlaufwerke und Fernzugriff (Abschnitt 16)
  bekommen Test-Apps nie, auch wenn ihre `app.conf` sie nennt.
- Die Antwort auf `installieren` nennt das Netz ausdrücklich (ab 202612211731), z. B. „Netz Internet
  nur zu api.example.com über den Proxy wie installiert, kein LAN; netz_eingang gilt auf dem
  Testplatz nicht (kein Eingang aus dem Heimnetz)“; davor stand dort nur „Netz nein“.

Archive aus `entpacken.conf` packt der Ablauf „Testpaket“ wie der Katalog aus; wird das Testpaket
dadurch größer als 90 MB (z. B. Apps mit Wine, Compiler, Laufzeit), lehnt er es mit Hinweis ab –
dann ein privates Testpaket nehmen.

**Test-Laufzeit** (art = laufzeit, Abschnitt 11; ab 202612052325): Ein Testpaket
mit `art = laufzeit` (z. B. `chromium` vor der Aufnahme in den Katalog, als privates Testpaket)
wird nicht zur Test-App, sondern nach **Bestätigung am Bildschirm** (Dialog „TEST-Laufzeit
installieren?“, bis 4 min – `installieren` in einen eigenen Block) zur Laufzeit aller Web-Apps,
des Browsers und von Claude (jeweils beim nächsten Start), auch der Test-Apps. Sie ist überall
als Test-Laufzeit gekennzeichnet (Leiste, Apps & Rechte, App-Store), bekommt keine Store-Updates
und lässt sich über die App-Verwaltung weder zurücksetzen noch entfernen. Zurück auf die vorige
Laufzeit bzw. das Chromium des Systems (ab 202612062219 gibt es keines: ohne vorige Laufzeit
fehlt Chromium danach, bis die Laufzeit aus dem Store kommt): `paket kennung=<k>` + `entfernen` (abgelehnt, solange
etwas aus ihr läuft – erst die Test-Apps `beenden`), Testplatz abschalten oder Neustart (dann
auch, wenn noch etwas aus ihr läuft; laufende Programme behalten sie bis zum Ende).
Mit demselben Update starten Test-Apps auch dann, wenn eine Laufzeit oder ein Werkzeug
(`werkzeuge = …`) installiert ist (vorher brach der Start ab, Web-Test-Apps zeigten kein Fenster).

**Private oder große Testpakete** (keine Katalog-App, private App, Paket über 90 MB): im
privaten `saalburg-test` einen Zweig `testpaket/<name>` pushen mit `testpaket.conf`
(`kennung = <k>`, `sha256 = <sha256 von app.tar>`) und dem App-Ordner als tar in Teilen:
`tar -cf app.tar -C <app-ordner> . && split -b 50M app.tar teile/app.tar.` Der Ablauf dort
prüft wie dieser Katalog, signiert mit dem Testschlüssel, legt ein Release mit Anhang
`<k>.ostest` (bis 1 GB) an, löscht den Zweig und schreibt die Auftragszeile
`paket kennung=<k> quelle=privat release=<tag> sha256=<…>` in den Release-Text
(`gh api repos/timelesstalesclassics/saalburg-test/releases/tags/<tag>`).

**MCP** unterliegt denselben Regeln wie `foto`, Eingaben und `protokoll`: im Sichtschutz
abgelehnt; Argumente mit 4–8-stelligen Ziffernfolgen werden nicht übergeben (bei Web-Apps
auch keine Eingabe in Passwort-/Code-Felder); in Antworten werden Bilder, Ton und
Binärdaten entfernt (für Bilder `foto` benutzen), Werte unter `cookie`, `token`, `password`,
`authorization`, `session` u. Ä. ersetzt und alle Texte gefiltert; was kein JSON ist, kommt
nicht an. Antworten gehen bis 6000 Byte hinaus (danach gekürzt mit Hinweis). Bei Web-Test-Apps
ist der MCP-Server die Browser-Steuerung von Saalburg (Werkzeuge wie bei der Steuerung durch
Claude, Abschnitt 9). Vor Saalburg 202612222018 kam jede Antwort über 2 KB nicht an – darunter die
Werkzeugliste der Browser-Steuerung (`mcp tools/list`), vom Block kam nur „ok“.

**Anmeldung**: Je App stellt der Eigentümer eine Stufe ein.
- *abgemeldet* (Standard): alles kommt beim Chat an.
- *Testkonto*: Der Eigentümer meldet sich selbst im Testfenster an. Solange er dort tippt oder
  klickt (und 15 s danach) oder den Knopf „Sichtschutz“ gedrückt hat, lehnt der Testplatz Fotos
  und Eingaben ab – einfach später wiederholen.
- *echtes Konto*: keine Fotos, nur Text (ok/Fehler, Messwerte, streng gefilterte Protokolle;
  MCP-Antworten nur „erfolgreich“ oder „Fehler“, außer `tools/list`). Ein `foto` landet beim Eigentümer zum
  Schwärzen; erst nach seiner Freigabe kommt es als eigener Kommentar ins Issue.

**Nie** (Saalburg lehnt ab): Passwörter oder Codes tippen (Ziffernfolgen mit 4–8 Stellen, auch
über MCP; bei Web-Apps nichts in Passwort- oder Code-Felder; bei anderen Engines kann Saalburg
Passwortfelder nicht erkennen – Anmeldefelder dort nicht ansteuern), Anmelde-QR-Codes weitergeben (jeder QR-Code
im Foto wird geschwärzt), Zwei-Faktor-Abfragen bestätigen. Zugangsdaten gehören weder in
Blöcke noch in Repos; Protokolle werden vor dem Senden gefiltert.
Als Passwort- oder Code-Feld gilt bei Web-Apps das Feld mit Fokus mit `type=password`,
`autocomplete` `current-password`, `new-password`, `one-time-code`, `cc-number` oder `cc-csc`, oder
mit Name, Kennung, Beschriftung oder Platzhalter nach OTP, TOTP, TAN, PIN, 2FA, MFA, Passcode,
Kennwort, Sicherheits- oder Bestätigungscode; im Zweifel (Feld in einem iframe, Prüfung nicht
möglich) ebenfalls. Die Ablehnung nennt das Merkmal, z. B. `(type=password)`. Bis Saalburg
202612151746 galt durch einen Fehler jedes Feld einer Web-App als solches (z. B. Suchfelder).

**Öffentlich bleibt nur**: im PR die Zeile mit der Prüfsumme und höchstens
„Getestet auf dem Testplatz, Bericht privat“. Store-Bilder dürfen aus Fotos der Stufe
*abgemeldet* stammen, wenn sie nur Beispielinhalte zeigen.

---

## 16. Fernzugriff, begrenztes Netz, Netzlaufwerke

### Fernzugriff (gekoppelte Geräte im LAN)

Ein mit Saalburg gekoppeltes Gerät (gedacht: iPhone mit Safari) erreicht im lokalen Netz die
Web-Oberfläche einer App. Der Nutzer schaltet den Fernzugriff in den Einstellungen ein (Standard:
aus), koppelt Geräte per QR-Code (Einmalcode, danach ein Gerätetoken) und kann sie jederzeit
entfernen. Saalburg spricht HTTPS auf **einem Port** (8443): Startseite unter `/`, jede App unter
`/apps/<kennung>/`.

Adresse und Kopplung (ab 202612211731): Anzeige, QR-Code und Zertifikat tragen die Adressen des
Rechners im Heimnetz, die bevorzugte zuerst – dieselben wie `SAALBURG_HEIMNETZ_ADRESSE`, nie die
eines Netz-Raums (vorher konnte mit einer App mit `netz_eingang` eine solche Adresse im QR-Code
stehen). Kopplung, Zertifikat und Freigaben überstehen Neustarts: Das Serverzertifikat ändert sich
nicht wegen einer anderen Reihenfolge der Adressen oder wegen App-Räumen, nur wenn eine neue
Adresse dazukommt (dann von derselben Zertifizierungsstelle; ein Gerät, das ihr vertraut, merkt
nichts). Ein Gerät ist für eine Adresse gekoppelt; bekommt der Rechner im Heimnetz eine andere,
wird über sie neu gekoppelt – deshalb im Router eine feste Adresse für den Rechner vergeben. Apps
merken davon nichts.

- **app.conf**:
  - `fernzugriff = /, /api` – Pfade, die gekoppelte Geräte erreichen dürfen (Präfixe; `/` = alles).
  - `fernzugriff_sicher = /werkstatt` – heikle Pfade: brauchen je Gerät eine eigene Freigabe am
    Bildschirm (Standard: aus). Heikle Pfade gehen vor: was darunter liegt, ist heikel, auch
    wenn `fernzugriff = /` gesetzt ist. Höchstens 8 Pfade je Zeile, nur `A–Z a–z 0–9 / - _ .`,
    kein `..`, kein `//`, kein `/` am Ende. Beides erscheint im Installationsdialog.
- **Verbindung zur App**: Saalburg setzt `SAALBURG_FERN_SOCKET=$XDG_RUNTIME_DIR/fern.sock`.
  Die App betreibt dort einen **HTTP/1.1-Server am Unix-Socket** (kein Netzrecht nötig, kein
  Port, kein 127.0.0.1). Socket beim Start anlegen (alte Datei vorher löschen). Jede Anfrage
  kommt auf einer **eigenen Verbindung** mit `Connection: close`; kurze Anfragen warten also nie
  hinter langen (Longpoll, große Downloads).
- **Pfade**: Das Gerät ruft `https://<adresse>:8443/apps/<kennung>/<pfad>` auf; die App
  bekommt `/<pfad>` (ohne Präfix) und dazu `X-Forwarded-Prefix: /apps/<kennung>`. Am besten
  **relative Links** benutzen (`api/x`, `../werkstatt/`); wer absolute Pfade braucht, setzt das
  Präfix davor. Weiterleitungen der App (`Location: /x`) legt Saalburg unter das Präfix.
  `fernzugriff`/`fernzugriff_sicher` beziehen sich auf die Pfade ohne Präfix.
- **Kopfzeilen** (vom Gerät gesendete gleichnamige werden immer entfernt):

  | Kopf | Inhalt |
  |---|---|
  | `X-Saalburg-Geraet` | feste ID des Geräts (8 Hex-Zeichen) |
  | `X-Saalburg-Geraet-Name` | Name, den der Nutzer beim Koppeln gab (UTF-8, Prozent-kodiert) |
  | `X-Saalburg-Bereich` | `normal` oder `sicher` (Anfrage liegt in `fernzugriff_sicher`) |
  | `X-Forwarded-Prefix` | `/apps/<kennung>` |
  | `X-Forwarded-Proto`, `-For`, `-Host` | `https`, Adresse des Geräts, Host der Anfrage |

  Die Anmeldung macht Saalburg: Kommt eine Anfrage an, ist das Gerät gekoppelt und für diesen
  Bereich freigegeben. Eigene Passwörter braucht die App nicht.
- **Cookies**: Alle Apps teilen sich einen Ursprung. Saalburg setzt deshalb vor jeden
  Cookie-Namen der App ihre Kennung, legt `Path` unter `/apps/<kennung>/`, entfernt `Domain` und
  gibt ihr nur ihre eigenen zurück (für die App unsichtbar). `__Host-` wird zu `__Secure-`.
  `SameSite` ist immer `Lax` (ab 202612212043; eine Angabe der App wie `Strict` oder `None` wird
  ersetzt) – wie die Anmeldung des Geräts selbst: Öffnet der Nutzer die App über einen Link aus
  einer anderen App oder nach der Zertifikatswarnung, gehen Anmeldung und Cookies der App mit.
- **Was Saalburg ablehnt**: Anfragen fremder Seiten (`Sec-Fetch-Site` same-site/cross-site außer
  Navigation, fremder `Origin` bei POST/PUT/…), Abrufe aus der Seite einer anderen App (Referer
  unter `/apps/<andere>/`, außer Navigation), Pfade mit `..`, `%2F`, `%00`. Die App bekommt sie
  nie zu sehen. Ab 202612212043 kommt alles außer GET, HEAD und OPTIONS nur an, wenn der Browser
  zeigt, dass es von der eigenen Seite stammt (`Sec-Fetch-Site: same-origin`, sonst gleicher
  `Origin` bzw. `Referer`); eine Anfrage ganz ohne diese Angaben wird abgelehnt (Browser schicken
  sie bei POST, `fetch` und Formularen von selbst). WebSockets nicht von fremdem `Origin`.
- **GET ändert nichts**: Navigation von außen (Link, Lesezeichen, QR-Code) kommt angemeldet an.
  Was etwas auslöst oder speichert, gehört in POST/PUT/DELETE – nie in einen GET-Link. Eine vollständige Trennung wie zwischen fremden Websites ist das nicht (gleicher
  Ursprung): Fernzugriff nur für Apps, denen der Nutzer vertraut; Steuerfunktionen immer in
  `fernzugriff_sicher`.
- **Fehler, die das Gerät sieht** (Seite plus Kopf `X-Saalburg-Fehler`): `401` nicht gekoppelt,
  `403` Bereich nicht freigegeben bzw. heikel ohne Freigabe, `404` App ohne Fernzugriff, `502`
  App läuft nicht (oder kein `fern.sock`), `503` Fernzugriff aus, `504` App antwortet 300 s nicht.
- **Längen**: Longpoll bis 300 s je Antwortkopf; danach wird gestreamt, ohne Puffern und ohne
  Größengrenze (große Binärdateien gehen). Hochladen ebenso (Content-Length oder chunked).
  WebSocket (`Upgrade: websocket`) wird durchgereicht.
- **Schlaf**: Eine App, die aus der Ferne benutzt wird, bleibt wach (40 s nach der letzten
  Anfrage); eine schlafende wird bei einer Anfrage aufgetaut.
- **Grenzen** (in der eigenen Oberfläche deutlich sagen): Ein Stopp über das Netz ersetzt
  **nie den physischen Not-Halt** an der Maschine (WLAN, Akku, Ruhezustand des Telefons).
  Rechte und Einstellungen bestätigt der Nutzer nur am Bildschirm; ab Saalburg 202612071819 kann
  er Installationen aus dem öffentlichen Katalog auf einem Gerät mit dem Recht „darf Freigaben
  erteilen“ bestätigen (Seite `/freigaben`, Abschnitt 12) – Apps sehen davon nichts. Nur
  Gegenstellen mit privaten Adressen (LAN, auch über ein VPN wie WireGuard ins Heimnetz; es zählt
  die private Adresse, nicht das Subnetz); kein offener Port ins Internet.

### Begrenztes Netz (`netz_ziele`, `netzwerk = lan:…`)

Für Apps ohne Internet, die einzelne Rechner im LAN brauchen (z. B. eine Maschinensteuerung).
Die App lebt dann in einem eigenen Netz-Raum (Netz-Namensraum mit veth-Paar zum System,
nftables-Regel), den alle ihre Prozesse (Fenster, MCP-Server) teilen.

- **app.conf**: `netz_ziele = steuerung (Maschinensteuerung), pc2` – nur Namen
  (`a–z 0–9 -`, höchstens 4), optional mit Beschreibung in Klammern. Die Adresse steht nicht im
  Paket: der Nutzer trägt sie in den Einstellungen ein (`192.168.1.50:8080`, nur private
  IPv4-Adressen). Erscheint im Installationsdialog.
- **Art je Ziel** (ab Saalburg 202611301537): `name:tcp` (Vorgabe ohne Angabe), `name:udp`,
  `name:tcp+udp`; dazu `+broadcast` (nur mit `udp`, höchstens ein Ziel je App), z. B.
  `netz_ziele = steuerung:tcp+udp+broadcast (PlanetCNC-Steuerung)`. Der Installationsdialog
  zeigt „TCP, UDP, Broadcast im eigenen Subnetz“.
  - **UDP**: Datagramme an genau Adresse:Port des Ziels; Antworten kommen zurück.
  - **Broadcast**: Die App sendet an `255.255.255.255:<Port des Ziels>` (mit `SO_BROADCAST`).
    Saalburg schickt das als Broadcast in das Subnetz des Anschlusses, in dem die eingetragene
    Adresse liegt (z. B. `192.168.1.255`), nur an diesen Port; liegen zwei Anschlüsse im selben
    Subnetz (WLAN und ein Kabel mit fester Adresse zur Steuerung, ab Saalburg 202612011732), nur
    über den Anschluss, über den die Adresse erreicht wird; Antworten von Geräten aus genau
    diesem Subnetz, die binnen 10 s kommen, erreichen den Socket der App mit der Adresse des
    Geräts als Absender. Liegt die Adresse in keinem direkt angeschlossenen Netz, geht nichts
    hinaus. Grenzen: höchstens 20 Broadcasts je 10 s, je höchstens 1472 Bytes. Gedacht für die
    Geräte-Suche; danach spricht die App per UDP/TCP mit der eingetragenen Adresse – andere
    Geräte, die auf die Suche antworten, kann sie sehen, aber nicht direkt erreichen. Andere
    Ports, Multicast und Broadcast ins Internet gibt es nicht.
- **Feste Ziele**: `netzwerk = lan:192.168.1.50:8080, lan:192.168.1.51:502` – nur private
  IPv4-Adressen, höchstens 4; erscheinen im Installationsdialog. Nur für Ziele, deren Adresse
  wirklich feststeht; sonst `netz_ziele`. Zusammen höchstens 4 Ziele.
- **In der App**: `SAALBURG_ZIEL_STEUERUNG=192.168.1.50:8080` (Name groß, `-` wird `_`), feste
  Ziele als `SAALBURG_ZIEL_LAN1`, `…_LAN2`. Die App verbindet sich ganz normal per TCP mit genau
  dieser Adresse und diesem Port (UDP nur mit `:udp`). Alles andere (andere Ports, Internet, DNS,
  IPv6, Saalburg selbst) geht nicht. Fehlt die Variable, ist kein Ziel eingetragen: der App-Oberfläche einen
  Hinweis zeigen („in den Einstellungen eintragen“), nie eine Adresse raten.
- Die Prozesse der App teilen sich im Raum ihre eigene Schleife (`127.0.0.1`); für Fenster und
  MCP-Server trotzdem `$SAALBURG_APP_SOCKET` nehmen (Abschnitt 9), das geht immer.
- Änderungen gelten beim nächsten Start der App. Nur IPv4; vor Saalburg 202611301537 nur TCP.

### Eingang aus dem Heimnetz (`netz_eingang`, ab Saalburg 202612191946)

Für Apps, die Verbindungen von Geräten im Heimnetz annehmen (z. B. ein Messgerät, das per MQTT
an die App sendet), ohne dafür ganz ins Netz zu müssen. Ab Saalburg 202612202033 ist das der
einzige Weg, Verbindungen aus dem Netz anzunehmen – mit `netzwerk = ja` darf eine App nicht
lauschen (Abschnitt 7).

- **app.conf**: `netz_eingang = mqtt:tcp:1883 (MQTT vom Messgerät)` – Name (`a–z 0–9 -`),
  `tcp` oder `udp`, Port 1025–65535 (nicht 8443, 47800, 47801), optional eine Beschreibung;
  höchstens 4. Nicht zusammen mit `netzwerk = ja` oder `kvm = ja`. Im Installationsdialog:
  „Eingehend aus dem Heimnetz: … – nur von privaten Adressen im Heimnetz (auch VPN), nie aus dem
  Internet“.
- Die App bekommt einen Netz-Raum wie beim begrenzten Netz (auch ohne `netz_ziele`). Saalburg
  nimmt Verbindungen an seinen eigenen Adressen auf diesem Port an und reicht sie in den Raum
  weiter; die App lauscht dort ganz normal auf `0.0.0.0:<port>` und sieht die echte Adresse des
  Geräts.
- **Nur aus dem Heimnetz**: Absender mit privater IPv4-Adresse (10/8, 172.16/12, 192.168/16,
  169.254/16 – nicht 100.64/10). Über das VPN des Routers zählt das wie das WLAN. Nur IPv4: über
  IPv6 – auch eine Portfreigabe im Router – kommt nichts an. Von Saalburg selbst und aus anderen
  Apps geht der Eingang nicht.
- Ein Port gehört höchstens einer App; ist er schon belegt, startet die zweite nicht (Meldung im
  Protokoll). Änderungen gelten beim nächsten Start der App.
- **Adresse des Rechners im Heimnetz** (ab Saalburg 202612202249, nur mit `netz_eingang`): Im
  Netz-Raum sieht die App nur ihre eigene Raumadresse. Damit sie sagen kann, was im Gerät
  einzutragen ist, bekommt sie die Adressen, unter denen Geräte im Heimnetz den Rechner erreichen,
  nur lesend:
  - beim Start `SAALBURG_HEIMNETZ_ADRESSE` – IPv4-Adressen mit Komma ohne Leerzeichen, die erste
    ist die bevorzugte; leer, wenn der Rechner gerade keine hat;
  - `$XDG_RUNTIME_DIR/heimnetz-adresse` – dieselben Adressen, je Zeile eine (leere Datei: keine).
    Saalburg ersetzt die Datei (neue Datei, umbenannt), sobald sich die Adressen ändern (neue
    Adresse per DHCP, Kabel statt WLAN). Ein Dienst, der länger läuft, liest die Datei bei Bedarf
    neu oder beobachtet den Ordner mit inotify (`IN_MOVED_TO`); die Umgebung gilt erst beim
    nächsten Start.
  - Nur private Adressen (10/8, 172.16/12, 192.168/16), höchstens 4; ein Anschluss mit fester
    Adresse nur für einzelne Ziele (Abschnitt 7) steht zuletzt. IPv6 gibt es nicht (der Eingang
    ist nur IPv4).
- Absichern bleibt Sache der App (Anmeldung, Prüfung der Daten): Jedes Gerät im Heimnetz kann
  den Port erreichen.

### Internet nach Namen (`netz_internet`, ab Saalburg 202612191946)

Für Apps, die nur wenige feste Dienste im Internet brauchen (z. B. eine Preis- oder
Wetter-Schnittstelle), statt `netzwerk = ja`.

- **app.conf**: `netz_internet = api.example.com, api.example.org:8443` – Namen (keine
  IP-Adressen, keine Platzhalter), ohne Port 443; höchstens 8. Nicht zusammen mit
  `netzwerk = ja` oder `kvm = ja`. Im Installationsdialog: „Internet nur zu: …“.
- Die App bekommt einen Netz-Raum und darin **nur einen Weg hinaus**: Saalburgs Proxy, Adresse in
  `HTTPS_PROXY`/`https_proxy` (`http://<adresse>:3128`). Gängige HTTP-Bibliotheken nehmen ihn von
  selbst; sonst `CONNECT <name>:<port> HTTP/1.1` an ihn schicken und danach TLS sprechen.
- Der Proxy lässt nur `CONNECT` genau auf die Namen und Ports der Liste zu (sonst 403), löst den
  Namen selbst auf (die App hat kein DNS) und verbindet nur mit öffentlichen Adressen (ein Name,
  der auf eine Adresse im Heimnetz zeigt: 502). Danach muss **TLS** kommen, mit genau diesem
  Namen als SNI – sonst schließt er, bevor das Ziel etwas sieht. Unverschlüsselt geht nichts.
- Grenzen: höchstens 32 Verbindungen gleichzeitig, 10 s für Anfrage und TLS-Beginn, nach 15 min
  ohne Daten geschlossen. Mit `netz_ziele` kombinierbar (LAN-Ziele direkt, Internet über den
  Proxy).

### Netzlaufwerke (`netzlaufwerk`)

Saalburg verbindet Windows-Freigaben (SMB) selbst; Zugangsdaten gibt nur der Nutzer am
Bildschirm ein, sie sind für Apps und Claude unsichtbar.

- **app.conf**: `netzlaufwerk = gcode (G-Code-Ablage)` – ein Name. Der Nutzer richtet das
  Laufwerk mit diesem Namen in den Einstellungen ein und gibt es der App frei („darf schreiben“,
  Standard: aus).
- **In der App**: `SAALBURG_NETZLAUFWERK=/daten/netz/<name>` (nur gesetzt, wenn freigegeben
  und eingerichtet). Lesen und schreiben, nichts ausführen. Zusätzlich die Gruppe des Laufwerks.
- **Rechnernamen** (`//RECHNER/freigabe`, `nas.fritz.box`, `pc.local`) löst Saalburg selbst im
  LAN auf (DNS-Server des Routers, NetBIOS, mDNS), auch wenn der DNS-Schutz aktiv ist (ab
  202611241046). Findet es den Rechner nicht, steht das in den Einstellungen; dann die IP eintragen.
- **Fehlt das Laufwerk** (Rechner aus, Netz weg), schlagen Zugriffe fehl (`EACCES`, `EIO`,
  `EHOSTDOWN`). Die App sagt das klar und versucht es später wieder; Saalburg verbindet von
  selbst neu. Erst schreiben, dann umbenennen (`datei.tmp` → `datei.nc`), damit die Gegenseite
  nie halbe Dateien sieht.
- Claude sieht ein Laufwerk nur, wenn der Nutzer „Claude darf schreiben“ einschaltet (eigener
  Schalter, unabhängig von dem der App). Ohne Freigabe ist es für Claude bzw. die App unsichtbar.

### Beispiel: Maschinen-App mit Werkstatt-Monitor

1. app.conf: `fernzugriff = /` (bzw. die Seiten), `fernzugriff_sicher = /werkstatt` (Monitor mit
   Notstop/Stop/Pause und alles, was die Maschine betrifft), `netz_ziele = steuerung
   (Maschinensteuerung)` (bei Bedarf `steuerung:tcp+udp+broadcast`), `netzlaufwerk = gcode (G-Code
   für die Steuerung)`, `hintergrund = ja`, `unterbrechung_sperren = ja` (nur während eines
   Programmlaufs melden, Abschnitt 8), `saalburg = <Version mit diesen Fähigkeiten>`. Kein
   `netzwerk = ja`.
2. Den lokalen Server statt an `127.0.0.1:<port>` an `$SAALBURG_FERN_SOCKET` binden (Unix-Socket;
   z. B. `socketserver.UnixStreamServer` oder `aiohttp.web.UnixSite`). Für das eigene Fenster
   kann er zusätzlich weiter auf 127.0.0.1 hören (im eigenen Netz-Raum; mit `netzwerk = ja` ab
   Saalburg 202612202033 nur an einem zufälligen Port, Abschnitt 7).
3. Alle Links und `fetch`-Pfade relativ (oder mit `X-Forwarded-Prefix` davor); die Seite liegt
   am Gerät unter `https://<Saalburg>:8443/apps/<kennung>/`.
4. Gerät aus `X-Saalburg-Geraet`/`-Name` anzeigen (z. B. „Stopp vom iPhone“), Bereich
   aus `X-Saalburg-Bereich` prüfen: Steuerknöpfe nur bei `sicher`.
5. Notstop/Stop/Pause: kurze POST-Anfrage, sofort antworten (`200` mit Ergebnis, nicht erst nach
   der Maschine), Zeitstempel zurückgeben; die Seite zeigt Erfolg/Fehler sofort. Start, Resume,
   Open und Close nie über den Fernzugriff anbieten.
6. Steuerung über `$SAALBURG_ZIEL_STEUERUNG` (nur Notstop, Stop, Pause), G-Code ins
   `$SAALBURG_NETZLAUFWERK` (erst `.tmp`, dann umbenennen) – nur geprüften G-Code; ungeprüfter
   bleibt in einem Entwurfsordner.
7. Auf der Monitorseite gut sichtbar: „Ersetzt nie den Not-Halt an der Maschine.“

---

## 17. Virtuelle Maschinen (QEMU, KVM)

**Saalburg stellt Apps kein QEMU bereit** – weder im System noch als Werkzeug-App. Eine App, die
virtuelle Maschinen startet (`kvm = ja`), **bringt ihr QEMU selbst mit**: Programme, Bibliotheken
(außer musl) und Firmware im eigenen Paket, gebaut so, dass sie aus dem schreibgeschützten
Paketordner laufen und ihren Ort selbst finden (Bibliotheken über `RUNPATH` `$ORIGIN/…`; QEMU
findet seine Firmware relativ zum Programm, wenn sie unter `../share/qemu` neben `bin/` liegt).
Archive gehören nicht entpackt in Git, sondern in `entpacken.conf` (Abschnitt 19, z. B. mit
`nach=qemu`). QEMU steht unter der GPL: Quellenliste, Lizenztexte und die Bauanleitung (configure-
Aufruf, Geräteauswahl, eigene Patches) gehören ins Paket, die Quell-Archive über `quelltext.conf`
neben das Paket (README des Katalogs).

**Beispiel: der VM-Läufer** (ab 1.9) bringt ein schlankes, aus dem Quelltext gebautes QEMU unter
`qemu/` mit: `qemu/bin/qemu-system-x86_64` und `qemu/bin/qemu-img`, nur x86_64 mit KVM (TCG nur
für Tests ohne KVM), nur die Maschine `q35` und die Geräte, die er braucht (Liste in
`qemu/bau/geraete.mak`), Usernet (libslirp), ohne Oberflächen, Audio-Treiber und Module;
Firmware SeaBIOS und OVMF unter `qemu/share/qemu` (`edk2-x86_64-code.fd`, Vorlage für die
Variablen `edk2-i386-vars.fd`; eine beschreibbare Kopie gehört nach `$HOME`). Quellen, Lizenzen
und Bauanleitung: `qemu/QUELLEN.txt`, `qemu/LIZENZEN/`, `qemu/bau/`. Andere Apps nutzen dieses
QEMU nicht mit (fremde Pakete sind gesperrt), sondern bringen ihr eigenes mit – gern nach
demselben Muster.

**Geschichte:** Von Saalburg 202611260908 bis 202612031701 lag QEMU im System (`/usr/bin`,
`/usr/share/qemu`); ab 202612031701 fehlt es dort. Danach gab es kurz eine Werkzeug-App `qemu`
(`werkzeuge = qemu`); sie ist aus dem Katalog genommen. Apps mit `werkzeuge = qemu` oder festen
Pfaden unter `/usr/bin` bzw. `/usr/share/qemu` auf ein eigenes QEMU im Paket umstellen. Jede App
mit eigenem QEMU darf es starten – ohne Recht `kvm` aber nur emuliert (TCG, langsam).

**Recht `kvm`** (app.conf `kvm = ja`):
- Erst wirksam, wenn der Nutzer in den Einstellungen → Apps & Rechte den Schalter „Virtuelle
  Maschinen“ einschaltet (oder `app einstellung <k> kvm ja` am Bildschirm bestätigt). Der
  Installieren-Dialog und die Store-Seite zeigen „Virtuelle Maschinen (KVM): möglich (aus, bis
  du es in den Einstellungen einschaltest)“.
- Dann: Zusatzgruppe `kvm` (34) und Landlock für `/dev/kvm` (öffnen, ioctl). Sonst nichts: kein
  `/dev/net/tun`, kein vhost, keine Brücke, kein root.
- Gilt beim nächsten Start der App. Ist das Recht aus oder hat der Rechner keine
  Virtualisierung (bzw. läuft Saalburg selbst in einer VM ohne verschachtelte
  Virtualisierung), fehlt `/dev/kvm` bzw. lässt sich nicht öffnen: die App fällt auf TCG zurück
  (`-accel kvm -accel tcg`) oder meldet es. Den Grund kann sie selbst erkennen: `/dev/kvm` fehlt
  und `/proc/cpuinfo` hat kein `vmx`/`svm` → Virtualisierung im BIOS/UEFI aus (Linux streicht
  `vmx`, wenn die Firmware VT-x sperrt); `/dev/kvm` da, aber Gruppe `kvm` fehlt in den eigenen
  Gruppen → Recht aus bzw. erst nach dem Start eingeschaltet.
- Nur für installierte Apps (Katalog, lokaler Katalog); auf dem Testplatz gilt `kvm` wie in der
  app.conf.

**Netz**: Eine App mit `kvm = ja` (egal ob eingeschaltet) kommt nie ins LAN. Mit
`netzwerk = ja` läuft sie in einem eigenen Netz-Namensraum, der nur Internet und den
DNS-Server erreicht – nicht Router, Drucker, Maschinensteuerung oder Saalburg selbst, kein
IPv6. `netz_ziele` und `netzwerk = lan:…` sind mit `kvm = ja` verboten (Katalog und
App-Verwaltung lehnen ab). Für die VM heißt das: **nur Usernet** (`-nic user,…`, slirp);
`10.0.2.2` in der VM ist die Schleife der App (eigene Server der App auf `127.0.0.1`), nicht
der Rechner. `hostfwd` auf `127.0.0.1` der App geht.

**Speicher und Prozesse**: Die VM zählt zur cgroup der App: `ram_max` muss RAM der VM plus
etwa 300 MB für QEMU abdecken (z. B. `ram_max = 6144M` für `-m 4G`). `pids.max` 512 reicht für
QEMU mit einigen Kernen.

**Lebenszyklus**: Wie jede App wird sie eingefroren, wenn sie 10 s nicht zu sehen ist – die VM
steht dann still (Abschnitt 8). Soll die VM weiterlaufen (z. B. lange Tests), `hintergrund = ja`
setzen.

**Anzeige**: Ein eigenes QEMU-Fenster (GTK/SDL) gibt es nicht. `-display none` mit
`-serial`, QMP/Monitor über einen Unix-Socket in `$XDG_RUNTIME_DIR` und `screendump` für
Bilder; ein Fenster zeichnet die App selbst (z. B. aus `screendump` oder VNC auf
`127.0.0.1` in ihrem Namensraum).

**Seccomp**: `io_uring` und `userfaultfd` sind gesperrt (Abschnitt 4): kein `aio=io_uring`,
keine Postcopy-Migration; QEMU fällt von selbst auf Threads bzw. `poll` zurück.

Beispiel (Terminal-App):

```
kennung  = vmlabor
version  = 1.0
art      = terminal
start    = exec /daten/apps/vmlabor/aktuell/start.sh
kvm      = ja
netzwerk = ja
ram_max  = 6144M
hintergrund = ja
saalburg = 202611271230
```

`apps/vmlabor/entpacken.conf` legt das eigene QEMU-Archiv (bin/, lib/, share/qemu/) nach `qemu/`:

```
entpacken = vmlabor-qemu-1.tar.xz sha256=<hex> nach=qemu
```

```
Q=/daten/apps/vmlabor/aktuell/qemu
[ -x "$Q/bin/qemu-system-x86_64" ] || { echo "QEMU fehlt im Paket – App neu installieren"; exit 1; }
[ -f "$HOME/vars.fd" ] || cp "$Q/share/qemu/edk2-i386-vars.fd" "$HOME/vars.fd"
"$Q/bin/qemu-system-x86_64" -accel kvm -accel tcg -cpu host -m 4G -smp 4 -machine q35 \
  -drive if=pflash,format=raw,readonly=on,file=$Q/share/qemu/edk2-x86_64-code.fd \
  -drive if=pflash,format=raw,file=$HOME/vars.fd \
  -drive file=$HOME/platte.qcow2,if=virtio -nic user,model=virtio-net-pci \
  -display none -serial unix:$XDG_RUNTIME_DIR/seriell.sock,server,nowait
```
(`-cpu host` nur mit KVM; ohne KVM `-cpu max`.)

---

## 18. Läufer-Apps (`laeufer = ja`)

Für Apps, die im Hintergrund lange rechnen – vor allem Tests in virtuellen Maschinen (der
VM-Läufer) –, aber nur, wenn der Nutzer es ausdrücklich erlaubt. Ab Saalburg 202611261345.

**Bedingungen** (Katalog und App-Verwaltung lehnen sonst ab): `art = terminal`, kein
`steuerung = claude`, keine `verbindung`, kein `fernzugriff`/`fernzugriff_sicher`, keine
`ordner`, kein `netzlaufwerk`. Meist zusammen mit `kvm = ja` und `netzwerk = ja` (dann nur
Internet, Abschnitt 17; im eigenen Netz-Raum darf die App Ports binden, z. B. für Weiterleitungen
von QEMU). Ohne `kvm` gilt für `netzwerk = ja` Abschnitt 7: nicht lauschen (ab Saalburg
202612202033). Nur installierte Apps, nicht auf dem Testplatz.

**Freigabe**: Der Nutzer gibt die App in den Einstellungen → Apps & Rechte auf ihrer Karte frei:
1, 4 oder 8 Stunden, bis zu einem Zeitpunkt (höchstens 31 Tage) oder unbegrenzt; „Beenden“
jederzeit. Die Leiste zeigt jede Freigabe („<Name> 3:41 · Pause“ bzw. „· niedrige Priorität“).
Nur echte Eingaben am Bildschirm geben frei, Claude kann es nicht. Nach einem Neustart ist die
Freigabe aus.

**Lebenszyklus**:
- Ohne Freigabe läuft die App nicht. Die Kachel in der Übersicht öffnet die Einstellungen,
  nicht die App.
- Mit Freigabe startet Saalburg `start` ohne Terminal und ohne Fenster (stdin `/dev/null`,
  stdout/stderr nach `$HOME/laeufer.log`) in der Sandbox der App. Endet die App von selbst,
  startet Saalburg sie frühestens nach 30 s neu, solange die Freigabe gilt.
- Endet die Freigabe (Ablauf, „Beenden“, Ausschalten): `SIGTERM` an die Prozessgruppe, nach 15 s
  `cgroup.kill`. Auf `SIGTERM` Laufendes sauber abbrechen und enden. Ebenso nach einem Update (ab
  Saalburg 202612202249; nicht, solange eine App „nicht unterbrechen“ meldet) – danach startet die
  neue Fassung gleich, solange die Freigabe gilt.
- Sie wird nie wegen Unsichtbarkeit eingefroren (kein Fenster), wohl aber bei Nutzung (unten).

**Zustand** `/run/laeufer/<kennung>/zustand` (nur lesbar, wird ersetzt – bei Bedarf neu lesen,
alle paar Sekunden reicht), Zeilen `schlüssel=wert`:

| Schlüssel | Bedeutung |
|---|---|
| `freigabe` | `ja`/`nein` |
| `bis` | Ende als Unix-Sekunden (UTC) oder `unbegrenzt` |
| `pause` | `ja`: **nichts Neues anfangen** (jemand arbeitet am Rechner und `nutzung` ist `drosseln` oder `anhalten`) |
| `nutzung` | `weiterarbeiten` (Vorgabe), `drosseln` oder `anhalten`: was Saalburg bei Nutzung tut |
| `benutzung` | `ja`: jemand arbeitet am Rechner (Eingaben oder Ton in den letzten 5 min) – nur zur Anzeige (ab 202611262215) |
| `prioritaet` | `niedrig`: die App arbeitet bei Nutzung weiter, aber nachrangig (`weiterarbeiten`); sonst `normal` (ab 202611262215) |
| `kvm` | `ja`: Recht „Virtuelle Maschinen“ ist jetzt an. Fehlt der App trotzdem der Zugriff auf `/dev/kvm` (Recht erst nach ihrem Start eingeschaltet), soll sie sich zwischen zwei Aufträgen beenden – Saalburg startet sie nach 30 s mit dem Recht neu (ab 202611262215) |
| `vms`, `kerne`, `ram_mb` | VMs gleichzeitig, Kerne je VM, RAM je VM (MB) – vom Nutzer gewählt |
| `kerne_gesamt`, `ram_gesamt_mb` | Grenzen der ganzen App: `cpu.max` (höchstens N−1 Kerne) und `memory.max` (VMs × (RAM + 512 MB) + 768 MB) |
| `sperre` | `ja`: eine App meldet „nicht unterbrechen“ (Abschnitt 8); dann steht auch `pause=ja`, und Saalburg drosselt mindestens (`cpu.idle`, ein Kern). Die App soll keine Aufträge annehmen und laufende Arbeit anhalten, bis `sperre=nein` (der VM-Läufer hält seine VMs mit SIGSTOP an und setzt danach fort); Zeitgrenzen der laufenden Arbeit um die Pause verlängern |
| `rechner` | Name dieses Rechners, den der Nutzer in Einstellungen → System & Updates wählt (sonst von Saalburg aus der Hardware abgeleitet); leer = ohne Namen. Für Apps, die Arbeit unter mehreren Rechnern aufteilen: Aufträge mit Ziel nur annehmen, wenn es dieser Name ist (ab 202612021217; fehlt die Zeile, wie leer) |

**Ressourcen und Nutzung**: `memory.max` setzt Saalburg aus der Einstellung (das `ram_max` der
app.conf gilt für Läufer-Apps nicht); höchstens N−1 Kerne, und dem System bleiben mindestens
4 GB bzw. 3/8 des RAM. Bei Nutzung (Eingaben oder Ton in den letzten 5 Minuten):
- „weiterarbeiten“ (Vorgabe, ab 202611262215): `pause` bleibt `nein`, die App darf weiter neue
  Arbeit beginnen; Saalburg stellt sie nach hinten – Rechenzeit nur, wenn nichts anderes sie will
  (`cpu.idle`, gegenüber allem im System), Plattenzugriffe in der I/O-Klasse idle. Kerne und RAM
  bleiben wie eingestellt. Längere Laufzeiten einplanen (Zeitgrenzen großzügig).
- „drosseln“: `pause=ja`; laufende Arbeit mit `cpu.idle` auf einem Kern.
- „anhalten“: `pause=ja`; die ganze App eingefroren, bis 5 Minuten Ruhe ist.

Die App soll keine neue Arbeit beginnen, solange `pause=ja`. Die Grenzen setzt nur Saalburg; die
App kann sie nicht ändern. Läufer-Apps haben ab 202611262215 eine eigene cgroup außerhalb der
übrigen Apps (nur für Saalburg von Belang).

**Tokens**: Braucht die App Zugangsdaten (der VM-Läufer: zwei GitHub-Tokens), trägt der Nutzer
sie auf ihrer Karte ein; sie liegen als `/daten/system/laeufer/<kennung>/token-lesen` und
`token-auftraege` (nur die App liest sie). Nicht in Protokolle schreiben; Code, den die App
ausführt und der nicht von ihr stammt (z. B. Test-Skripte), mit Landlock davon fernhalten.

**Rückmeldung**: bis zu 6 Zeilen Text in `$XDG_RUNTIME_DIR/laeufer.status` (atomar ersetzen); die
Einstellungsseite zeigt sie auf der Karte der App, solange sie freigegeben ist.

**Werkzeuge**: Für FAT-Abbilder ohne Einhängen liegen `mcopy`, `mmd` & Co. (mtools) im System.

---

## 19. Große Pakete und Werkzeug-Apps (ab Saalburg 202611261611)

Für Werkzeuge wie Zig, Wine oder später eine Bau-App: Hunderte MB, Zehntausende Dateien, und
mehrere Apps sollen dasselbe Werkzeug nutzen, ohne es doppelt mitzubringen. (QEMU ist keine
Werkzeug-App: Apps mit `kvm = ja` bringen es selbst mit, Abschnitt 17.)

**Große Pakete**
- Archive (das offizielle Zig-Archiv, Alpine-Pakete …) legt die App nicht entpackt in Git ab und
  entpackt sie auch nicht beim ersten Start nach `$HOME`, sondern nennt sie in
  `apps/<kennung>/entpacken.conf` (Datei im App-Ordner oder https-Adresse, mit SHA-256;
  README des Katalogs). Der Katalog prüft und entpackt sie beim Bauen ins Paket.
- Über 90 MB oder über 20 000 Einträge wird das Paket komprimiert (OSAPP2, zstd). Saalburg prüft
  die Signatur, bevor es entpackt, entpackt ohne Rechte, vergleicht das Ergebnis mit der
  signierten Prüfsumme und packt dann aus wie immer: nach `/daten/apps/<kennung>/<version>`,
  root-eigen, für die App nur lesbar. Grenzen: 2 GB komprimiert, 4 GB entpackt, 100 000
  Einträge; vorher prüft Saalburg den freien Platz.
- Solche Pakete und alle Werkzeug-Apps stehen als Release-Anhang im Katalog (Adresse, Größe und
  SHA-256 im signierten Katalog). Eine veröffentlichte Version ändert sich nie mehr: für
  Änderungen `version` erhöhen.
- `saalburg = 202611261611` (oder neuer) ist für komprimierte Pakete, `werkzeug` und
  `werkzeuge` Pflicht; ältere Systeme zeigen „Braucht Saalburg vom …“.

Eine **Laufzeit** (`art = laufzeit`, Abschnitt 21) ist keine Werkzeug-App: `werkzeuge = chromium`
geht nicht; Web-Apps bekommen sie von selbst.

**Werkzeug-App** (`werkzeug = ja`): eine normale App (meist Terminal mit MCP-Server für Claude),
deren installiertes Paket andere Apps nutzen dürfen. Sie selbst bekommt dadurch keine Rechte.
Ihr Paket ist für Nutzer nur lesbar: Caches, Präfixe und Einstellungen legt das Werkzeug im
`$HOME` der nutzenden App ab (`XDG_CACHE_HOME` usw. zeigen dorthin). Programme darin also so
bauen, dass sie aus einem schreibgeschützten Ordner laufen und ihren Ort selbst finden (relativ
zur Programmdatei, nicht über feste Pfade). Keine Links im Paket. Ab Saalburg 202611271230
nimmt Saalburg auch Namen mit `@` an (z. B. `node_modules/@npmcli`, mit `app packen`); der Bau
dieses Katalogs bleibt bei `. _ - +`.

**Nutzende App** (`werkzeuge = zig >=1.1, wine =11.0-1`, höchstens 4):

| Angabe | Saalburg nimmt |
|---|---|
| `zig` | die installierte aktuelle Version |
| `zig >=1.1` | die aktuelle Version, wenn sie mindestens 1.1 ist |
| `wine =11.0-1` | genau diese Version – **Versionsbindung**: sie bleibt installiert, auch wenn die Werkzeug-App neuer wird, solange eine App sie bindet |

- In der Sandbox der App (und ihres MCP-Servers) ist genau dieser Ordner lesbar und ausführbar:
  `$SAALBURG_WERKZEUG_<KENNUNG>` (z. B. `$SAALBURG_WERKZEUG_ZIG/zig/zig`). Andere Versionen und
  `/daten/apps/<werkzeug>/aktuell` einer anderen Version bleiben gesperrt; ohne Angabe sieht
  eine App nichts von fremden Paketen. Immer den Pfad aus der Umgebung nehmen, nie
  `/daten/apps/<werkzeug>/aktuell` fest eintragen.
- Das Werkzeug läuft als Prozess der nutzenden App: mit ihrer Kennung, ihrem Netz, ihrer
  RAM-Grenze und ihren Rechten. Braucht es mehr (z. B. GPU für Wine), muss die nutzende App das
  Recht selbst anfordern.
- Fehlt das Werkzeug beim Start (entfernt, Bedingung nicht erfüllt), startet die App ohne die
  Variable: dann bitte verständlich melden („Werkzeug Wine fehlt – im Store installieren“).
- Installieren: Der Store holt fehlende Werkzeuge mit, der Nutzer bestätigt App und Werkzeug in
  einem Dialog (mit Herausgeber, Umfang und den eigenen Rechten des Werkzeugs). Ohne Werkzeug
  lehnt Saalburg die App ab. Bindet eine App eine ältere Version, legt Saalburg sie neben die
  aktuelle („vorgehalten“). Der Katalog hält gebundene Versionen bereit, solange eine App sie
  bindet.
- Anzeige: Installationsdialog, Store-Seite und Einstellungen → Apps & Rechte („Werkzeuge: wine
  (genau 11.0-1) – nur lesen und ausführen“; bei der Werkzeug-App „genutzt von …“). Entfernt der
  Nutzer ein Werkzeug, das Apps nutzen, warnt der Dialog.
- Test-Apps (Testplatz) sehen die Werkzeuge der echten Installation ebenso, nur lesbar, unter
  demselben Pfad.

**Modelle einer Werkzeug-App** (ab Saalburg 202701012234): große Dateien, die nicht ins Paket passen
(z. B. KI-Modelle). Saalburg lädt sie erst, wenn eine App sie anfordert und der Nutzer zustimmt –
einmal je Rechner, für alle Apps, die das Werkzeug nutzen, nur lesbar.

- Werkzeug-App, app.conf: `werkzeug = ja` und `modelle = huggingface.co` (erlaubte Adressen,
  höchstens 8; steht im Installationsdialog, eine neue Adresse ist ein neues Recht). Dazu
  `modelle.conf` im Paket, also mitsigniert, höchstens 32 Einträge, alle Angaben Pflicht:

  ```
  [z-image]
  titel = Z-Image Turbo (Bildmodell)
  datei = z-image-turbo.gguf
  adresse = https://huggingface.co/<projekt>/resolve/<fester Stand>/z-image-turbo.gguf
  groesse = 6543210987
  sha256 = <64 Hex-Zeichen, klein>
  lizenz = Apache-2.0
  ```

- Nutzende App (`werkzeuge = <werkzeug>`): `$SAALBURG_WERKZEUG_<KENNUNG>_DATEN` ist der Ordner mit
  den Dateien. Die Dateien nur nehmen, wenn `zustand` unten `da` ist. Befehle am Dienst
  (`$SAALBURG_DIENST`, Abschnitt 3):

  | Befehl | Antwort |
  |---|---|
  | `MODELLE <werkzeug>` | `OK {"ordner": …, "modelle": [{name, titel, datei, groesse, lizenz, zustand, bytes, grund}]}` |
  | `MODELL_LADEN <werkzeug> <name>` | `OK` sofort; Saalburg fragt am Bildschirm |
  | `MODELL_ABBRECHEN <werkzeug> <name>` | `OK` |

  `zustand`: `fehlt`, `gefragt`, `wartet` (mit `grund`), `laedt`, `prueft` (jeweils `bytes` von
  `groesse`), `da`, `fehler` (mit `grund`), `abgelehnt`. Etwa einmal je Sekunde abfragen. Nach einem
  Nein lehnt Saalburg 30 Sekunden lang ab (`NICHT_VERFUEGBAR`). Nur auf eine Handlung des Nutzers
  hin anfordern, nicht beim Start.
- Saalburg lädt ein Modell nach dem anderen, setzt nach Unterbrechungen fort, lässt 2 GB frei und
  wartet, solange eine App „nicht unterbrechen“ meldet. Umleitungen sind erlaubt (nur https). Eine
  Datei gilt erst, wenn Größe und SHA-256 stimmen.
- Der Nutzer sieht, lädt und löscht Modelle unter Einstellungen → Apps & Rechte auf der Karte der
  Werkzeug-App; im Terminal `app modelle`. Dateien, die keine installierte Version der Werkzeug-App
  mehr nennt, löscht Saalburg, beim Entfernen der Werkzeug-App alle.
- Test-Apps (Testplatz) können vorhandene Modelle lesen und ab Saalburg 202701021517 auch anfordern; der
  Dialog heißt dann „TEST: Modell laden?“.
- Rechenaufträge nutzen die Modelle, die auf dem anderen Rechner liegen (Abschnitt 20).
- KI-Modelle und -Programme für alle Apps bringt `ki` mit: Abschnitt 23.

**Werkzeug-Apps für Claude** (ab Saalburg 202611271230): Große Programme, die Claude im
Terminal braucht (Node.js mit npm, FFmpeg, Java …), kommen nicht ins Systemabbild, sondern als
Werkzeug-Apps, die der Nutzer für Claude freigibt.
- **Claude-Werkzeuge** im Katalog (`node`, `ffmpeg`, `java`, `gh`, Store-Kategorie
  „Claude-Werkzeuge“): eigenständig gebaut – sie bringen alle Bibliotheken außer musl selbst mit
  (`werkzeug/SYSTEM.txt` nennt nur musl und Grundpakete wie busybox, bei gh zusätzlich git) und
  brauchen deshalb keinen Neubau je System-Update. Eigene Werkzeug-Apps sollten es ebenso halten.
  Ab Saalburg 202611301243 zeigt der Store die Kategorie als eigenen Abschnitt mit dem Hinweis
  „für Claude“ und auf der Store-Seite einen Kasten „Für Claude – ein Werkzeug, keine App mit Fenster“.
- **Freigabe** nur durch den Nutzer: ab Saalburg 202611301243 unter **Einstellungen → Claude →
  Werkzeuge** (alle installierten Werkzeug-Apps mit 1, 4 oder 8 Stunden, „Bis …“, „Unbegrenzt“,
  „Beenden“, Restzeit, laufenden Bereichen und „Läufe beenden“; die Karte in Apps & Rechte zeigt
  nur noch den Stand und führt dorthin), davor in Einstellungen → Apps & Rechte auf der Karte der
  Werkzeug-App („Claude darf nutzen“); „Beenden“ nimmt sie zurück. Claude kann sie nur anfragen (`app einstellung <kennung> claude ja <N>h`, Dialog mit
  Herausgeber, Befehlen und Dauer; ab Saalburg 202611271810 ist die Dauer Pflicht, „unbegrenzt“
  wählt nur der Nutzer); `=<version>` statt `ja` bindet genau diese Version (sie bleibt
  bei Updates installiert, wie bei `werkzeuge = … =<version>`). Ohne Freigabe sieht Claude die
  Befehle nicht im PATH. Entfernen der Werkzeug-App löscht die Freigabe; eine neue Installation
  muss neu freigegeben werden.
- **Gesperrt ohne Freigabe** (ab Saalburg 202611271810): In jeder installierten Version einer
  Werkzeug-App gehört jeder Eintrag außer `app.conf` der Gruppe claude ohne Gruppenrechte; Claude
  kommt dann auch mit vollem Pfad nicht an das Paket, nur an die freigegebene Version. Apps, die das
  Werkzeug mit `werkzeuge = …` nutzen, sehen es unverändert. Werkzeuge dürfen sich also nicht auf
  Gruppenrechte ihrer Dateien verlassen.
- **Befehle**: jede ausführbare Datei in `bin/` des Pakets (gewöhnliche Dateien, nicht versteckt)
  steht unter demselben Namen am Ende des PATH von Claude (Systembefehle gehen vor). Saalburg
  startet sie über einen Starter, der bei jedem Aufruf die Freigabe prüft, und ruft dann
  `$SAALBURG_WERKZEUG_<KENNUNG>/bin/<befehl>` mit dem vollen Pfad auf. Programme in `bin/` müssen
  daher ihren Ort selbst finden (z. B. Shell-Hülle mit `readlink -f "$0"`) und dürfen nicht
  davon ausgehen, unter `/usr` zu liegen; Bibliotheken über `RUNPATH` (`$ORIGIN/…`) oder die
  Hülle. Sie laufen **als claude, mit Claudes Rechten** (Netz, Claudes Home und Projekte), nicht
  in der Sandbox der Werkzeug-App; das Paket bleibt nur lesbar (Caches, globale Installationen
  nach `$HOME`, z. B. npm mit `NPM_CONFIG_PREFIX=$HOME/.local`).
- **Umgebung**: `SAALBURG_WERKZEUG_<KENNUNG>` (Ordner der freigegebenen Version) und
  `SAALBURG_WERKZEUG_GRUPPE` (Name des Bereichs, s. u.) im gestarteten Programm.
- **Jeder Start in eigenem Bereich**: ein cgroup-Bereich `konsole/werkzeuge/<kennung>-<pid>`
  (Systemmonitor: `claude/werkzeug-…`), als Einheit beendbar (Nutzer: „Läufe beenden“ auf der
  Karte; Claude: `app werkzeuge beenden <kennung>`). Ab Saalburg 202611271810 mit Grenzen je
  Lauf: RAM wie die Speichergrenze der Werkzeug-App (Abschnitt 4: `ram_empfehlung` bzw. Wahl des
  Nutzers), `memory.high` knapp darunter, höchstens N−1 Kerne, 4096 Prozesse; alle Läufe zusammen
  höchstens drei Viertel des RAM. Wird es eng, endet der ganze Lauf – Werkzeuge mit großem
  Speicherbedarf (z. B. ein LanguageTool-Server mit Java) sollten eine passende `ram_empfehlung`
  mitbringen.
- **Passung zum System** (ab Saalburg 202611271810): Eine Werkzeug-App aus Alpine-Paketen kann in
  `werkzeug/SYSTEM.txt` die Pakete des Systemabbilds nennen, auf die sie baut (Kopf, Leerzeile, dann
  Zeilen `<paket> <version>` bis zur nächsten Leerzeile). Saalburg vergleicht das beim Start, nach
  Installationen und nach einem System-Update mit seiner Paketliste und meldet fehlende Pakete und
  neue Hauptversionen (`app werkzeuge`); dann das Werkzeug neu bauen.
- **Ablauf**: 5 Minuten vor dem Ende einer befristeten Freigabe meldet Saalburg es in der Leiste
  und in `/run/werkzeuge/claude/ablauf`; danach startet kein Befehl des Werkzeugs mehr (Rückgabe
  126) und laufende Prozesse werden beendet. Werkzeuge sollten Zwischenstände schreiben und
  `SIGKILL` ohne Schaden überstehen.
- **Lizenzen**: Werkzeug-Apps aus fremder Software bringen Lizenztexte und Quellenhinweise im
  Paket mit (z. B. `LIZENZEN/`, `QUELLEN.txt`).

**Beispiel**: Eine Bau-App mit Zig:

```
kennung   = bau
werkzeuge = zig >=1.1
saalburg  = 202611261611
```

```sh
"$SAALBURG_WERKZEUG_ZIG/zig/zig" build -Dtarget=x86_64-linux-musl   # Cache in $HOME/.cache/zig
```

Zig-App ab Version 2.0 enthält zwei Fassungen; der bisherige Pfad behält seinen Compiler:

| Pfad | Zig | Angabe |
|---|---|---|
| `$SAALBURG_WERKZEUG_ZIG/zig/zig` | 0.16.0 | `werkzeuge = zig >=1.1` (wie bisher, nichts zu ändern) |
| `$SAALBURG_WERKZEUG_ZIG/zig-0.17/zig` | 0.17.1 | `werkzeuge = zig >=2.0` |

Die Projektdatei `.zig-version` gilt nur im Terminal und in den MCP-Werkzeugen der Zig-App. Eine
nutzende App wählt die Fassung über den Pfad.

**Noch nicht**: ein Sysroot mit Kopfdateien des Systems (Wayland, EGL, GLES, ALSA) für native
Apps auf dem Gerät. Bis dahin baut man native Apps mit `saalburg-test sysroot` auf dem Rechner.

---

## 20. Rechenaufträge für Apps (`auslagern = ja`)

Saalburg-Rechner im Heimnetz lassen sich am Bildschirm miteinander koppeln (Einstellungen →
Rechenaufträge, auf beiden Rechnern). Ein gekoppelter Rechner kann dann Rechenarbeit übernehmen:
er bekommt ein Programm und Dateien, rechnet in einer eigenen Sandbox und schickt Ausgabe,
Rückgabewert und neue Dateien zurück. Eine **rechenintensive App** kann das selbst nutzen, wenn
sie es anfordert und der Nutzer es erlaubt. Mindestversion: Abschnitt 13, Zeile
„Rechenaufträge für Apps“.

### Recht

- app.conf: `auslagern = ja`. Im Installationsdialog steht „Rechnen auf gekoppelten Rechnern:
  möglich (aus, bis du es in den Einstellungen einschaltest)“.
- Der Nutzer schaltet es unter Einstellungen → Apps & Rechte („Auslagern“) ein oder bestätigt
  `app einstellung <kennung> auslagern ja` am Bildschirm. Es gilt sofort und lässt sich jederzeit
  wieder abschalten. Test-Apps auf dem Testplatz: siehe unten.
- Koppeln, „Aufträge annehmen“ und die Grenzen (RAM, Kerne, Dauer, Plattenplatz, gleichzeitig,
  Priorität „hoch“) stellt der Nutzer auf jedem Rechner selbst ein. Eine App kann daran nichts
  ändern.

- **Auf dem Testplatz** (ab Saalburg 202701021619): Test-Apps mit `auslagern = ja` dürfen auslagern, solange
  der Nutzer auf der Testplatz-Seite „Test-Apps dürfen auslagern“ eingeschaltet hat (Vorgabe aus, geht
  mit dem Testplatz wieder aus). Sonst `NICHT_VERFUEGBAR`. Alles andere wie bei einer echten App;
  Ergebnisse liegen im Datenordner der Test-App. Schaltet der Nutzer es aus, werden laufende
  Aufträge abgebrochen. Der andere Rechner braucht nur sein übliches „Aufträge annehmen“ und zeigt
  „TEST <Name>“.

### Schnittstelle

Über den Dienst der Oberfläche (`$SAALBURG_DIENST`, Abschnitt 3): eine Verbindung je Anfrage,
eine Zeile hin (bis 8 KB), eine Zeile zurück. Antworten:

- `OK <json>`: erledigt (Inhalt siehe unten).
- `NICHT_VERFUEGBAR <Grund>`: geht gerade nicht – kein Recht, Recht aus, kein Rechner gekoppelt,
  kein gekoppelter Rechner erreichbar oder bereit („Aufträge annehmen“ aus, dort läuft etwas,
  das nicht unterbrochen werden darf). **Die App rechnet dann selbst.**
- `FEHLER <Grund>`: die Anfrage ist falsch (Datei nicht erlaubt, Grenze überschritten, Nummer
  unbekannt …). Ältere Saalburg-Versionen antworten auf `RECHNEN_*` mit „FEHLER unbekannter
  Befehl“ – auch dann selbst rechnen.

| Anfrage | Antwort (`OK …`) |
|---|---|
| `RECHNEN_RECHNER` | `{version, schnittstelle, name, rechner: [{name, erreichbar, annehmen, version, fraese, nutzung, laufend, warteschlange, kerne_rechner, ram_rechner_mb, grenzen: {ram_mb, kerne, dauer_min, platz_mb, gleichzeitig, hoch}, gpu: {erlaubt, treiber, speicher_mb}, grund}]}` – fragt jeden gekoppelten Rechner (bis etwa 30 s, wenn einer aus ist) |
| `RECHNEN_STARTEN {"programm": …, "args": […], "dateien": […], "rechner": "", "prio": "niedrig", "ram_mb": …, "kerne": …, "dauer_s": …, "gpu": false}` | `{nr, eingabe_bytes, dateien}` – Auftrag im Hintergrund übergeben; `rechner` leer: der erste, der annimmt; ohne `ram_mb`/`kerne`/`dauer_s` gelten die Grenzen des Ziels |
| `RECHNEN_STATUS [nr]` | `{auftraege: [{nr, rechner, stand, zustand, start, ausgabe, ergebnis}]}` – `stand`: `wartet`, `laeuft`, `angehalten`, `fertig`, `abgelehnt`, `verloren` |
| `RECHNEN_ABHOLEN <nr>` | `{nr, fertig, stand, zustand, ordner, ausgabe_neu, fehler_neu}`, fertig zusätzlich `code`, `signal`, `grund`, `dateien` |
| `RECHNEN_ABBRECHEN <nr>` | `{nr, text}` – drüben beendet; danach liefert `RECHNEN_ABHOLEN` „abgebrochen“ und (Saalburg 202701022028 auf dem rechnenden Rechner) das Teilergebnis, siehe unten |

**Teilergebnis nach einem Abbruch** (ab 202701022028 auf dem rechnenden Rechner): Das Programm bekommt SIGTERM und
nach 5 s SIGKILL, danach kommen alle bis dahin geschriebenen Dateien wie bei einem normalen Ende. Eine
Datei kann mitten im Schreiben abgebrochen sein: unter einem Zwischennamen schreiben und erst fertig
umbenennen, dann zählt nur der endgültige Name. Kein Teilergebnis gibt es, wenn der Auftrag gerade
angehalten ist, noch wartet, zweimal abgebrochen oder am Bildschirm des anderen Rechners beendet wird.

**Programm**: eine Datei aus dem eigenen Paket – relativ zum Paket (`bin/rechne`) oder absolut
(`/daten/apps/<kennung>/aktuell/bin/rechne`). Sie geht mit (im Arbeitsordner als
`.programm/<name>`, ausführbar) und startet drüben dort mit `args`. Am sichersten ist ein
**statisch gelinktes** Programm (z. B. Zig mit `-target x86_64-linux-musl`): es läuft unabhängig
von der Saalburg-Version des anderen Rechners. Ein Skript mit `#!/bin/sh` oder `#!/usr/bin/python3`
geht auch (System-Python mit numpy, SciPy, Pillow, PyYAML, numba).

**Dateien**: nur aus dem eigenen Paket (`/daten/apps/<kennung>/…`) und dem eigenen Datenordner
(`$HOME/…`, relative Pfade gelten dort). Keine Links (in keinem Pfadteil), kein „..“, nur
gewöhnliche Dateien und Ordner; alles andere – auch `/tmp/…` (nimm `$HOME/tmp/…`) und fremde
Ordner – lehnt Saalburg mit `FEHLER` ab. Im Arbeitsordner liegen sie unter ihrem Namen, ein
Ordner mit seinem Inhalt; `ordner/` (mit Schrägstrich) legt nur den Inhalt ab.

**Ergebnis**: `RECHNEN_ABHOLEN` hängt neue Ausgabe an `$HOME/auslagern/<nr>/ausgabe.txt` und
`fehler.txt` an; ist der Auftrag fertig, kommen die neuen und geänderten Dateien des
Arbeitsordners nach `$HOME/auslagern/<nr>/ergebnis/` (nur gewöhnliche Dateien) und der Auftrag
ist danach weg. Saalburg schreibt nur dorthin. Aufräumen ist Sache der App. Nicht abgeholte
Aufträge löscht Saalburg nach 7 Tagen.

### Bibliotheken

- **Zig**: `beispiele/saalburg_rechnen.zig` (eine Datei, Zig 0.16, nur Systemaufrufe, keine
  Allokation: jede Funktion bekommt einen Puffer des Aufrufers): `rechner()`, `starten(auftrag)`,
  `status(nr)`, `abholen(nr)`, `abbrechen(nr)`; jede liefert `.ok`, `.nicht_verfuegbar` oder
  `.fehler`. Beispiel-App: `beispiele/zig-auslagern/` (Mandelbrot in Kacheln, ausgelagert oder
  selbst; dasselbe statische Programm ist App und Rechenprogramm).
- **Python**: `saalburg_dienst.rechner()`, `rechnen_starten(programm, args, dateien, …)` → Nummer,
  `rechnen_status([nr])`, `rechnen_abholen(nr)`, `rechnen_abbrechen(nr)`; nicht verfügbar:
  Ausnahme `saalburg_dienst.NichtVerfuegbar`.

Jede Anfrage wartet auf ihre Antwort (Starten so lange, wie das Übergeben der Dateien dauert).
In einer App mit Fenster in einem eigenen Thread aufrufen. Abholen etwa alle paar Sekunden.

### Regeln drüben

- Dieselbe Sandbox wie für Rechenaufträge von Claude: eigene Kennung je Auftrag, nur der
  Arbeitsordner und ein eigenes `/tmp` sind schreibbar, das System nur lesbar, fremde Prozesse
  unsichtbar; **kein Netz** (weder LAN noch Internet), kein Bildschirm, kein Ton; Grafikkarte nur auf
  Wunsch (unten).
- Die Grenzen des anderen Rechners gelten (RAM, Kerne, Höchstdauer, Plattenplatz); über der
  Grenze wird abgelehnt, nicht gekürzt. `SAALBURG_KERNE` nennt die erlaubten Kerne (ebenso
  `os.sched_getaffinity`, `PYTHON_CPU_COUNT`, `OMP_NUM_THREADS`).
- Priorität `niedrig` (Vorgabe: rechnet nur, wenn dort sonst nichts will), `normal`, `hoch`
  (nur, wenn dort erlaubt).
- Ist der andere Rechner belegt, wartet der Auftrag in einer Reihe (`stand: wartet`). Läuft dort
  etwas, das nicht unterbrochen werden darf (z. B. eine Maschinensteuerung, Abschnitt 8), nimmt er
  nichts Neues an und hält laufende Aufträge an (`stand: angehalten`), bis es vorbei ist.
- Der andere Rechner zeigt „Rechnet für <rechner> (App <Name>)“. Arbeitsordner und Daten werden
  danach gelöscht.
- Höchstens 4 offene (nicht abgeholte) Aufträge je App. Nur die App selbst sieht ihre Aufträge;
  Claude und andere Apps nicht.

### Auf der Grafikkarte rechnen (`"gpu": true`)

- Mindestversion 202612302031 auf **beiden** Rechnern. Die App setzt sie als `saalburg` in der
  app.conf: Ein älteres Saalburg beim Auftraggeber überliest den Wunsch.
- Der Nutzer schaltet auf dem anderen Rechner „Grafikkarte für Aufträge“ ein (Einstellungen →
  Rechenaufträge, Vorgabe aus). `RECHNEN_RECHNER` nennt die Karte: `gpu.erlaubt`, `gpu.treiber`
  (z. B. `amdgpu`, `i915`), `gpu.speicher_mb` (0: kein eigener Speicher oder unbekannt). Fehlt
  `gpu`, gibt es dort keine Karte oder Saalburg ist zu alt.
- Im Auftrag sind nur die Render-Knoten `/dev/dri/renderD*` offen, nie die Anzeige; `SAALBURG_GPU=1`
  ist gesetzt. **Vulkan-Lader und -Treiber schickt die App mit** (Saalburg hat keinen, Abschnitt 5)
  und zeigt mit `VK_DRIVER_FILES` darauf.
- Ein Auftrag gleichzeitig je Karte, weitere warten. Bei Karten mit eigenem Speicher bleiben 512 MB
  für die Oberfläche frei; was darüber hinausgeht, landet im langsameren Arbeitsspeicher oder
  schlägt fehl.
- Angehalten (Vorrang einer Maschinensteuerung, „Bei Nutzung: Anhalten“) schickt der Auftrag nichts
  Neues an die Karte; sein Grafikspeicher bleibt belegt.
- Geht es nicht: `NICHT_VERFUEGBAR <Grund>`. Eingaben gehen mit jedem Auftrag neu hinüber und zählen
  zum Plattenplatz – große Modelle deshalb nicht mitschicken, sondern als Modelle eines Werkzeugs.

### Werkzeuge und Modelle auf dem anderen Rechner (ab Saalburg 202701012234 auf beiden)

- `RECHNEN_STARTEN` mit `"werkzeuge": ["ki"], "modelle": ["ki/z-image"]`: nur Werkzeuge aus der
  eigenen app.conf. Genommen wird die Version, die dort installiert ist, mit den Modellen, die dort
  geladen sind; im Auftrag stehen `SAALBURG_WERKZEUG_<KENNUNG>` und `…_DATEN` wie in der App.
- `RECHNEN_RECHNER` nennt je Rechner `werkzeuge: [{kennung, version, modelle}]`, `modelle` sind die
  Namen der geladenen. Fehlt dort etwas oder hat der Nutzer das Werkzeug für Aufträge gesperrt:
  `NICHT_VERFUEGBAR <Grund>`. Laden kann man Modelle nur am anderen Rechner selbst.

**Gut einfügen**: Arbeit in Stücke teilen, die je ein Auftrag sind; nicht mehr Kerne verlangen,
als die Grenze erlaubt; Ergebnisse in Dateien schreiben (keine riesige Ausgabe); immer einen
Weg haben, selbst zu rechnen.

---

## 21. Laufzeiten (`art = laufzeit`, ab Saalburg 202612052325)

Eine Laufzeit ist eine Engine, die Saalburg als eigenes Paket herausgibt, statt sie fest ins
Systemabbild zu legen – heute nur die Browser-Engine **`chromium`** (Chromium aus Alpine Linux,
Sprachen Deutsch und Englisch). So bekommt Chromium Sicherheitsupdates, ohne dass das ganze
System neu kommt.

- **Wer sie nutzt**: Web-Apps (`art = web`), der mitgelieferte Browser und Claude. Native Apps und
  Terminal-Apps sehen sie nicht.
- **Installation**: Die erste Web-App bringt sie im selben Dialog mit („App und Laufzeit
  installieren?“); ein Update der Laufzeit allein zeigt „Genutzt von …“. Im Store steht sie unter
  „System“ mit dem Abzeichen „Laufzeit“. Sie hat keine eigenen Rechte: Chromium läuft immer mit
  den Rechten der App, die es startet, bzw. mit denen von Claude.
- **Ablage** wie jede App: `/daten/apps/chromium/<version>`, root-eigen, nur lesbar. In der Sandbox
  einer Web-App und des Browsers ist genau die Version lesbar und ausführbar, mit der die App
  gestartet wurde – `$SAALBURG_LAUFZEIT_CHROMIUM` nennt den Ordner; andere Versionen bleiben
  gesperrt. Nie `/daten/apps/chromium/aktuell` fest eintragen.
- **Updates**: Eine neue Version gilt für jede App ab ihrem nächsten Start; laufende Apps behalten
  ihre Version, bis sie enden (die Laufzeit-Seite im Store bietet „Jetzt neu starten“). Eine alte
  Version löscht Saalburg erst, wenn nichts mehr aus ihr läuft.
- **Entfernen** geht nicht, solange sie jemand nutzt (Web-Apps, Browser, Claude).
- **Mindestversion**: `laufzeit = chromium >=<version>` in der `app.conf` einer Web-App (ohne
  Angabe: die installierte). Eine Bindung an genau eine Version (`=`) gibt es nicht – eine
  Laufzeit wird nur neuer. Ist keine passende installiert, holt der Store sie mit.
- **Grafik und Video kommen vom System**: Grafiktreiber (Mesa), libva mit den Treibern für die
  Hardware-Videodekodierung, alsa-lib, fontconfig und Wayland liegen nicht in der Laufzeit, sondern
  im Systemabbild – passend zu Kernel und Firmware des Rechners. Ändert sich eines davon so, dass
  die Laufzeit nicht mehr passt, meldet die App-Verwaltung das; dann kommt eine neu gebaute
  Laufzeit über den Katalog.
- **Übergang** (202612052325 bis vor 202612062219): Solange die Laufzeit fehlt, starten Web-Apps
  und Browser das Chromium des Systems (Protokoll der App: „Laufzeit: chromium <v>
  (System-Rückfall)“, sonst „Laufzeit: chromium <v>“).
- **Ohne Chromium im System** (ab Saalburg 202612062219): Das Abbild enthält kein Chromium mehr –
  Web-Apps, Browser und Claude nutzen nur die Laufzeit. Niemand steht dadurch ohne Browser da:
  - Das System-Update übers Netz verlangt die Laufzeit; ist sie nicht installiert, holt es sie im
    selben Dialog aus dem Katalog (oder lehnt das Update mit Grund ab).
  - Der Installations-Stick trägt sie (`osproto/chromium.sqfs`): live vom Stick ist sie nur lesend
    eingehängt, Installieren und Aktualisieren vom Stick richten sie unter `/daten/apps/chromium`
    ein – auch ohne Netz. Eine gleiche oder neuere installierte Version bleibt.
  - Fehlt sie trotzdem (z. B. Stick ohne Laufzeit), startet Saalburg normal und sagt, was fehlt:
    Leiste „Chromium fehlt – im Store installieren“; eine Web-App oder der Browser startet dann
    nicht, sondern öffnet den App-Store bei der Laufzeit; `webfenster` und `chromium` im Terminal
    von Claude melden „Chromium fehlt“; `app laufzeit chromium --info` gibt `fehlt - - -`. Eine
    Web-App ohne passende Laufzeit installiert der Store nur zusammen mit ihr.
  - Für Apps ändert sich nichts, solange sie nicht `/usr/bin/chromium` oder `/usr/lib/chromium`
    fest eintragen (gibt es nicht mehr) – Chromium immer über die Laufzeit finden
    (`$SAALBURG_LAUFZEIT_CHROMIUM`, `app laufzeit chromium --programm`).
- **Nur vom Herausgeber**: Laufzeiten baut Saalburg selbst aus den Alpine-Paketen (mit
  `QUELLEN.txt`, `LIZENZEN/` und dem Quelltext der Copyleft-Teile im Release). Ein Paket mit
  `art = laufzeit` oder der Kennung `chromium` von anderen nimmt der Katalog nicht an.
- Claude findet sie mit `app laufzeit chromium --programm`; `chromium` im Terminal von Claude
  nimmt sie von selbst.

---

## 22. Webansicht für native Apps (`webansicht = ja`, ab Saalburg 202612141952)

Eine native App (`art = programm`) kann Saalburg ein HTML-Dokument – typisch eine Mail – in
einem Rechteck ihres **eigenen Fensters** zeigen lassen. Eine App kann Chromium nicht selbst
einbetten; Saalburg startet dafür ein eigenes, eingesperrtes Chromium aus der Laufzeit und legt
dessen Fläche als Unterfläche in das Rechteck. Die Ansicht wandert, rollt und verschwindet mit dem
Fenster der App, ist auf das Rechteck beschnitten und bekommt Eingaben nur dort.

### Recht

- `webansicht = ja` in der `app.conf`, nur bei `art = programm`. Der Installationsdialog nennt es
  „Webansicht (aus, bis eingeschaltet)“; der Nutzer schaltet es unter Einstellungen → Apps &
  Rechte → „Webansicht“ ein (oder bestätigt `app einstellung <kennung> webansicht ja`). Es gilt
  **sofort** (geprüft bei jeder neuen Ansicht), ein Neustart der App ist nicht nötig.
- Ohne Recht, mit ausgeschaltetem Recht oder auf einem älteren Saalburg bekommt die App keine
  Ansicht und zeigt ihren Text selbst (siehe „Fehler“).
- Die App braucht **keine Netzrechte**: Netz hat nur Saalburgs Bildholer, und auch der nur für
  Inhalte, die die App je Dokument freigibt.
- Test-Apps auf dem Testplatz bekommen die Ansicht, wenn ihre `app.conf` sie verlangt.

### Was Saalburg festlegt (nicht abschaltbar)

- **Eigene Prozesse je Ansicht**, eigene Kennung, eigene Sandbox: kein Zugriff auf Dateien und
  Daten der App, flüchtiges Profil (nichts bleibt von einer Ansicht zur nächsten), kein Netz.
- **Keine Skripte**, keine Cookies, kein Speicher (localStorage o. Ä.), keine Formulare, keine
  Plugins, keine Downloads, keine Entwicklerwerkzeuge, keine neuen Fenster.
- **Keine Navigation, Klick kopiert**: Ein Klick auf einen Link (auch `mailto:`, `tel:`) lädt
  nichts und öffnet nichts. Ab Saalburg 202612142113 legt Saalburg die Adresse in die
  Zwischenablage und zeigt kurz „Link kopiert“ in der Leiste; davor öffnete der Klick nichts und
  kopierte nichts. Die App bekommt die Adresse **zur Information** als Ereignis `link_geklickt` –
  sie soll daraufhin nichts von selbst öffnen.
- **Im Browser öffnen nur auf ausdrücklichen Wunsch**: `LINK_OEFFNEN <url>` am Dienst der
  Oberfläche (Abschnitt 3) öffnet einen Link als neuen Tab im Browser – aber nur, wenn der Nutzer
  es in der App ausdrücklich wählt (z. B. Menüpunkt oder Taste „Im Browser öffnen“), nie
  automatisch beim Klick. Nur `http(s)` und nur eine Adresse, die der Nutzer in den letzten
  2 Minuten in der Ansicht dieser App geklickt hat. Apps, die das nicht anbieten (etwa ein
  Mailprogramm, bei dem Kopieren genügt), brauchen `LINK_OEFFNEN` gar nicht.
- **Externe Inhalte** (Bilder, CSS, Schriften von fremden Servern) sind gesperrt (Tracking-Pixel).
  Die App gibt sie je Dokument frei („Bilder laden“); dann holt Saalburg nur `GET` über
  `http(s)`, nur Bilder, CSS und Schriften, ohne Cookies und ohne Referrer, mit Größen- und
  Zeitgrenzen. Die Server sehen dabei die Adresse des Anschlusses.
- **Eingebettete Bilder** (`cid:`) liefert die App mit dem Dokument (Name, MIME-Typ, Bytes);
  `data:`-Adressen gehen ohne weiteres.
- **Aussehen**: Eine Mail mit eigenen Farben oder Stilen erscheint, wie sie ist (meist hell). Nur
  eine Mail ganz ohne Farb- und Stilangaben bekommt Saalburgs Farben (dunkel) und seine
  Fließtext-Schrift. Im Zweifel bleibt es hell. Der Grundzoom folgt der Schriftgröße.
- Die Steuerung von Chromium (DevTools) hält allein Saalburg; die App bekommt nur die Ereignisse
  unten.

### Bedienung in der Ansicht

- Klick in die Ansicht gibt ihr den Tastaturfokus; Klick daneben in die App gibt ihn zurück
  (oder Anfrage `fokus`).
- Rollen (Mausrad, Pfeile, Bild auf/ab, Pos1/Ende, Leertaste), Markieren mit der Maus,
  **Strg+C** (Ereignis `kopiert`), **Strg+A**, **Zoom** mit Strg+Mausrad bzw. Strg+Plus/Minus/0.
- **Esc** und **Tab** (auch Umschalt+Tab) gehen als Ereignis `taste` an die App, die den Fokus
  zurückbekommt; ebenso jede andere Taste, mit der die Ansicht nichts anfängt (z. B. Entf, j/k,
  alle Kürzel mit Strg+Umschalt) – die App behält so ihre Tastenkürzel.
- **Rechtsklick**: kleines Saalburg-Menü „Kopieren / Alles auswählen / Link kopieren“ (Link
  kopieren legt die Adresse des Links unter dem Zeiger in die Zwischenablage). Mittlere und
  Seitentasten der Maus wirken in der Ansicht nicht.

### Schnittstelle (Wayland)

Saalburg bietet das globale Objekt `saalburg_webansicht_manager_v1` (Version 1) an. Am
einfachsten über den Baustein `beispiele/saalburg_webansicht.zig` (libwayland-client, ohne
wayland-scanner) und das Beispiel `beispiele/zig-webansicht`:

```zig
const webansicht = @import("saalburg_webansicht");
// im Listener der wl_registry (global):
if (webansicht.global(registry, name, interface, version)) return;
// nach dem ersten configure:
const a = try webansicht.Ansicht.oeffnen(flaeche, .{ .x = 0, .y = 64, .b = 900, .h = 576 }, .{
    .link = linkGeklickt, .hoehe = inhaltshoehe, .taste = taste, .fehler = fehler });
try a.zeigen(html, &.{.{ .cid = "logo@firma", .mime = "image/png", .daten = png }}, false);
a.verschieben(neues_rechteck);   // gilt mit dem nächsten wl_surface_commit der Fläche
a.schliessen();
```

Apps ohne libwayland sprechen das Protokoll direkt (Signaturen wie in Wayland: `i` int, `u` uint,
`s` Zeichenkette, `h` Deskriptor, `o` Objekt, `n` neues Objekt):

| Objekt | Anfrage (Opcode) | Signatur | Bedeutung |
|---|---|---|---|
| `saalburg_webansicht_manager_v1` | `destroy` (0) | – | |
| | `get_webansicht` (1) | `n o` | neue Ansicht für eine eigene `wl_surface` |
| `saalburg_webansicht_v1` | `destroy` (0) | – | Ansicht schließen (Chromium endet) |
| | `set_rechteck` (1) | `i i i i` | x, y, Breite, Höhe in Koordinaten der Fläche (logische Pixel; Saalburg skaliert immer mit 1). Gilt mit dem nächsten `commit` der Fläche, wie `wl_subsurface.set_position`. Breite oder Höhe 0: versteckt |
| | `bild` (2) | `s s h u` | cid, MIME-Typ, Datei (memfd), Größe: eingebettetes Bild für das nächste `zeigen` (höchstens 256 je Dokument, je 32 MB) |
| | `zeigen` (3) | `h u u` | HTML in UTF-8 als Datei (memfd), Größe (höchstens 32 MB), Flags (Bit 0: externe Inhalte laden). Ersetzt das vorige Dokument |
| | `fokus` (4) | – | Tastaturfokus in die Ansicht |

| Ereignis (Opcode) | Signatur | Bedeutung |
|---|---|---|
| `bereit` (0) | – | Chromium läuft; vorher geschickte Dokumente zeigt die Ansicht danach |
| `geladen` (1) | `u` | Dokument Nummer n ist geladen (n zählt die `zeigen` ab 1) |
| `link_geklickt` (2) | `s` | Adresse des geklickten Links (bis 3800 Bytes), zur Information; Saalburg hat sie schon kopiert (ab 202612142113) |
| `link_lang` (3) | `h u` | dasselbe für längere Adressen: Datei (memfd) und Größe |
| `inhaltshoehe` (4) | `i` | Höhe des Inhalts in Pixeln (nach dem Laden und nach Größenänderungen; der Zoom ist eingerechnet) |
| `taste` (5) | `u u` | Taste, die die Ansicht nicht braucht: evdev-Code (Esc 1, Tab 15, …), XKB-Umschaltmaske (Umschalt 1, Strg 4, Alt 8) |
| `kopiert` (6) | – | in der Ansicht wurde Text kopiert |
| `fehler` (7) | `u s` | Code und Text, siehe unten |

**Fehler** (Ereignis `fehler`): `1` kein Recht (fehlt in der `app.conf` oder ist aus – gleich nach
`get_webansicht`; das Objekt bleibt wirkungslos), `2` zu viele (höchstens 4 Ansichten je App),
`3` startet nicht, `4` beendet (z. B. abgestürzt – neu öffnen), `5` zu groß, `6` ungültige
Angaben. Bietet Saalburg das globale Objekt nicht an, ist es älter als 202612141952.

### Hinweise

- **Eine Ansicht offen halten**: Der Start kostet etwas (Chromium); `zeigen` ersetzt nur das
  Dokument. Je Ansicht rechnet Saalburg mit einigen hundert MB Speicher (eigene Grenze, nicht die
  der App).
- **Rollen**: Lange Mails rollen in der Ansicht selbst. Wer die Mail mit dem Kopf der App rollen
  lassen will, setzt das Rechteck auf `inhaltshoehe` (beschnitten wird an der Fläche) – bei sehr
  langen Mails besser nicht.
- **Größenänderung**: Die Lage folgt dem `commit` der App ohne Verzug; bei einer neuen Größe
  braucht Chromium ein bis drei Bilder, bis der Inhalt passt.
- **HTML vorher bereinigen** schadet nicht (Skripte, Formulare, iframes, Event-Attribute weg) –
  Saalburg sperrt sie ohnehin.
- **Schläft die App** (nicht zu sehen, Abschnitt 8), schläft ihre Ansicht mit.
- Drucken einer Mail gibt es über die Ansicht nicht; die App druckt wie bisher selbst über den
  Dienst (`DRUCKEN`, z. B. als PDF).
---

## 23. KI in eigenen Apps: Werkzeug-App `ki`, hier oder auf einem anderen Rechner

Saalburg 202701012234 oder neuer, auf beiden Rechnern. Die Werkzeug-App `ki` bringt Rechenprogramme,
Vulkan-Lader und AMD-Treiber mit; die Modelle lädt Saalburg auf Wunsch. Eine App braucht also nichts
davon im eigenen Paket. Grundlagen: Abschnitt 19 (Werkzeuge, Modelle) und 20 (Rechenaufträge).

| Fall | Wer rechnet | Was die App tut |
|---|---|---|
| Rechner mit AMD-Karte (z. B. ein PC) | die App selbst, in ihrer Sandbox | Programm aus `$SAALBURG_WERKZEUG_KI` starten |
| Rechner ohne (z. B. ein Mini-PC) | ein gekoppelter Rechner mit Karte | `RECHNEN_STARTEN` mit `gpu`, `werkzeuge`, `modelle` |
| keins von beidem | niemand | verständlich melden, was fehlt |

`ki` enthält nur den Treiber für AMD. Auf einer Intel-Grafik rechnet es nicht.

### app.conf

```
werkzeuge = ki >=1.1
gpu       = ja
auslagern = ja
saalburg  = 202701012234
```

`auslagern` ist aus, bis der Nutzer es einschaltet. Internet für Modelle braucht die App nicht, das
Laden übernimmt Saalburg. Der Store installiert `ki` mit, auch auf dem Rechner ohne Karte; Modelle
sind dort nicht nötig.

### Programme und Modelle

| Programm in `$SAALBURG_WERKZEUG_KI/kern/` | Aufgabe | Modelle (`ki/<name>`) |
|---|---|---|
| `sd-cli` | Bilder | `z-image`, `qwen3-4b`, `flux-vae`; Ausbessern dazu `z-image-control` |
| `sd-cli` | Vergrößern | `realesrgan-x4` |
| `sd-cli` | Clips | `fastwan-5b`, `umt5-xxl` (Decoder liegt im Paket: `kern/taew2_2.safetensors`) |
| `sehen` | Bilder beschreiben | `qwen3-vl-8b`, `qwen3-vl-8b-auge` |
| `audiocpp_cli` (ab 1.1) | Sprechen, Stimmen entwerfen, Nachhören | `qwen3-tts`, `qwen3-tts-entwurf`, `qwen3-asr` |
| `llama-completion` (ab 1.1) | Text | `qwen35-9b` oder `qwen35-4b` |

Dateinamen, Größen und Lizenzen stehen in `apps/ki/modelle.conf`. Die Programme finden Lader und
Treiber selbst: `LD_LIBRARY_PATH` und `VK_DRIVER_FILES` nicht setzen. Fehlt ein Modell oder ein
Programm, kommt es mit einer neuen Version von `ki` dazu; nicht im eigenen Paket mitbringen.

### Ein Skript für beide Wege

Ein Rechenauftrag startet immer ein Programm aus dem **eigenen** Paket. Am einfachsten ist ein
kleines Skript, das `ki` aufruft. Es läuft in der App und im Auftrag gleich, weil
`SAALBURG_WERKZEUG_KI` und `SAALBURG_WERKZEUG_KI_DATEN` in beiden gesetzt sind:

```sh
#!/bin/sh
# bin/bild.sh <Beschreibung> <Ausgabe.png>
K=$SAALBURG_WERKZEUG_KI/kern; M=$SAALBURG_WERKZEUG_KI_DATEN
# Im Auftrag ist $HOME der Arbeitsordner: Zwischenspeicher nach /tmp, sonst kommt er als Ergebnis zurück
[ -n "$SAALBURG_RECHENAUFTRAG" ] && export XDG_CACHE_HOME=/tmp/cache
exec "$K/sd-cli" --diffusion-model "$M/z-image-turbo-q4k.gguf" --llm "$M/qwen3-4b-q4km.gguf" \
  --vae "$M/vae.safetensors" --offload-to-cpu --diffusion-fa --cfg-scale 1 --steps 8 \
  -W 1024 -H 1024 -p "$1" -o "$2"
```

### Hier rechnen

1. `MODELLE ki` fragen. Sind alle nötigen Modelle `da`, das Skript als Unterprozess starten.
2. Fehlt eines: dem Nutzer Name und Größe zeigen und auf seinen Klick `MODELL_LADEN ki <name>`
   schicken, für jedes Modell einzeln. Saalburg fragt am Bildschirm; bis der Dialog offen ist, steht
   `zustand` noch kurz auf `fehlt` – Knopf so lange sperren.
3. Rechnen in einem eigenen Thread, Fortschritt aus der Ausgabe lesen, Abbrechen anbieten. Immer nur
   eine KI-Rechnung zugleich.

### Auf einem anderen Rechner rechnen

1. `RECHNEN_RECHNER` fragen und einen Rechner suchen, für den alles gilt:
   `erreichbar` und `annehmen`, `gpu.erlaubt` mit `gpu.treiber` = `amdgpu`, `ki` in `werkzeuge` mit
   den nötigen `modelle`, `grenzen.ram_mb` groß genug (für Bilder 8192; die Vorgabe ist 2048).
2. Auftrag starten, `rechner` auf den gefundenen setzen:

   ```json
   {"programm": "bin/bild.sh", "args": ["Ein Leuchtturm im Morgenlicht", "bild.png"],
    "rechner": "pc", "gpu": true, "werkzeuge": ["ki"],
    "modelle": ["ki/z-image", "ki/qwen3-4b", "ki/flux-vae"], "ram_mb": 8192, "dauer_s": 1200}
   ```

   Vorlagen (ein Foto, ein Text) kommen nach `$HOME` und in `dateien`, nie die Modelle.
3. Alle paar Sekunden `RECHNEN_ABHOLEN <nr>`: neue Ausgabe steht in
   `$HOME/auslagern/<nr>/ausgabe.txt` bzw. `fehler.txt`, am Ende das Bild in
   `$HOME/auslagern/<nr>/ergebnis/bild.png`. Nur bei `code` 0 übernehmen, danach aufräumen.
4. `wartet` und `angehalten` sind keine Fehler: „wartet auf pc“, „pc ist gerade beschäftigt“ anzeigen.

Python (`saalburg_dienst`, `werkzeuge`, `modelle()` und `modell_laden()` ab Saalburg 202701021517):

```python
import saalburg_dienst as sd
MODELLE = ["z-image", "qwen3-4b", "flux-vae"]

def passt(r):
    ki = next((w for w in r.get("werkzeuge", []) if w["kennung"] == "ki"), {})
    gpu = r.get("gpu") or {}
    return (r.get("erreichbar") and r.get("annehmen") and gpu.get("erlaubt") and gpu.get("treiber") == "amdgpu"
            and set(MODELLE) <= set(ki.get("modelle", [])) and r["grenzen"]["ram_mb"] >= 8192)

try:
    ziel = next((r["name"] for r in sd.rechner()["rechner"] if passt(r)), None)
except sd.NichtVerfuegbar as grund:
    ziel = None   # Recht aus oder kein Rechner gekoppelt: grund anzeigen
if ziel:
    nr = sd.rechnen_starten("bin/bild.sh", ["Ein Leuchtturm im Morgenlicht", "bild.png"], rechner=ziel,
                            gpu=True, werkzeuge=["ki"], modelle=["ki/" + m for m in MODELLE],
                            ram_mb=8192, dauer_s=1200)
```

Zig: `beispiele/saalburg_rechnen.zig`, Felder `gpu`, `werkzeuge` und `modelle` in `Auftrag`.

### Was der Nutzer einmal einstellt

Die App sieht am Ergebnis von `RECHNEN_RECHNER`, was fehlt, und sollte genau das sagen:

| Wo | Einstellung | Anzeichen, wenn sie fehlt |
|---|---|---|
| beide Rechner | Einstellungen → Rechenaufträge: koppeln | `NICHT_VERFUEGBAR`, kein Rechner gekoppelt |
| Rechner mit Karte | `ki` aus dem Store | `ki` fehlt in `werkzeuge` (auch, wenn es dort für Aufträge gesperrt ist) |
| Rechner mit Karte | Apps & Rechte → KI-Rechenkern → „Modelle“ laden | Name fehlt in `modelle` |
| Rechner mit Karte | „Aufträge annehmen“ | `annehmen` ist falsch |
| Rechner mit Karte | „Grafikkarte für Aufträge“ | `gpu.erlaubt` ist falsch |
| Rechner mit Karte | „RAM je Auftrag“ auf mindestens 8 GB | `grenzen.ram_mb` zu klein |
| Rechner mit der App | Apps & Rechte → App → „Auslagern“ | `NICHT_VERFUEGBAR`, Recht aus |

Modelle auf dem anderen Rechner kann die App nicht anfordern, das geht nur dort am Bildschirm.

### Testen

Auf dem Testplatz (Abschnitt 15) fordert eine Test-App Modelle aus der Liste von `ki` wie eine echte
App an (ab Saalburg 202701021517); bestätigen muss der Nutzer am Bildschirm. Modelle, die nicht in der
Liste stehen, lädt sie zum Ausprobieren mit `netz_internet` in ihren eigenen Ordner (`$HOME`);
bewährt sich eines, kommt es in eine neue Version von `ki`. Rechenaufträge gehen dort ab Saalburg
202701021619, wenn der Nutzer „Test-Apps dürfen auslagern“ einschaltet (Abschnitt 20); im Testauftrag dazu
schreiben, dass der Schalter und der zweite Rechner gebraucht werden. Die App muss auch ohne Modelle
und ohne zweiten Rechner sauber starten und sagen, was fehlt.
