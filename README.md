# App-Katalog von Saalburg

Apps für den App-Store von Saalburg (eigenes
schlankes Linux-System mit Claude Code). Jede App liegt als Quelle unter `apps/<kennung>/`;
GitHub baut daraus bei jeder Änderung signierte Pakete und einen signierten Katalog und legt
sie im Zweig [`veroeffentlicht`](../../tree/veroeffentlicht) ab.

Der App-Store lädt
`https://raw.githubusercontent.com/timelesstalesclassics/saalburg-katalog/veroeffentlicht/katalog.osk`,
prüft die Signatur mit dem öffentlichen Schlüssel `schluessel/saalburg-katalog.pub` (im System
mitgeliefert) sowie Größe und SHA-256 jedes Pakets. Installiert wird erst, wenn der Nutzer am
Bildschirm zustimmt; dabei zeigt das System Name, Version, Herausgeber und die Rechte der App.

## Apps

| Kennung | Art | Inhalt |
|---|---|---|
| `github` | Web-App | GitHub im eigenen Fenster; Steuerung durch Claude möglich (aus, bis eingeschaltet) |
| `claude-web` | Web-App | claude.ai im eigenen Fenster |
| `notizen` | Terminal | eine Notizdatei mit nano, ohne Internet |
| `rechner` | Terminal | Taschenrechner bc, ohne Internet |
| `sonnengrab` | Programm | Pyramiden-Plattformspiel mit Musik (Wayland, Ton, ohne Internet) |
| `bellum` | Programm | Bellum: Rundenstrategie 1864–1871 mit 3D-Gefechtsfeld (Godot 4.5, Wayland, OpenGL ES über die GPU, Ton, ohne Internet) |
| `mercurius` | Terminal | E-Mail über IMAP/SMTP, nur verschlüsselt (TLS/STARTTLS); Lesen, Antworten, Weiterleiten, Anhänge über „Dokumente“ (Internet) |
| `stilus` | Programm | Textverarbeitung: Word-Dateien (.docx) öffnen, bearbeiten und Word-lesbar speichern, auch .txt (Wayland, ohne Internet) |
| `tabula` | Programm | Tabellenkalkulation: Excel-Mappen (.xlsx) und CSV öffnen, bearbeiten und Excel-lesbar speichern, Formeln wie im deutschen Excel (Wayland, ohne Internet) |
| `ifcviewer` | Programm | Gebäudemodelle (IFC) ansehen: umkreisen, zoomen, schneiden und begehen; Geschosse und Bauteile ein/aus, Bauteil-Infos; Steuerung durch Claude (Wayland, OpenGL ES über die GPU, ohne Internet) |
| `whatsapp` | Web-App | WhatsApp Web im eigenen Fenster, Kopplung per QR-Code mit dem Handy; Downloads in den Dokumenten der App |
| `onedrive` | Web-App | OneDrive im eigenen Fenster (Microsoft-Konto); Downloads in den Dokumenten der App, ohne Ton |
| `youtube` | Web-App | YouTube im eigenen Fenster, mit Saalburg-Aussehen (`aussehen.css`); Steuerung durch Claude bei Bedarf |
| `amazon` | Web-App | Amazon.de im eigenen Fenster (eigenes Amazon-Konto); ohne Ton, Prime Video spielt nicht; Steuerung durch Claude bei Bedarf |
| `theatrum` | Programm | Prime Video (amazon.de) im eigenen Fenster mit eigenem Browser im Paket (Chromium für glibc aus Debian 13); lädt Widevine erst nach Zustimmung von Google, meist nur SD; Steuerung durch Claude bei Bedarf |
| `lexware-office` | Web-App | Ratio: Lexware Office (app.lexware.de) im eigenen Fenster (eigenes Lexware-Konto); Belege und Exporte über die Dokumente der App, ohne Ton; Steuerung durch Claude bei Bedarf |
| `ki` | Werkzeug | KI-Rechenkern für Apps wie `pictor` und `ifcviewer`: stable-diffusion.cpp und llama.cpp mit Vulkan samt AMD-Treiber; die Modelle (`modelle.conf`) lädt Saalburg auf Wunsch von huggingface.co, einmal je Rechner; nutzende Apps: `werkzeuge = ki >=1.0`, `gpu = ja` |
| `pictor` | Programm | Bilder aus einer Beschreibung erzeugen, lokal auf der eigenen AMD-Grafikkarte (etwa 8 GB): Live-Vorschau, Galerie, 4-fach vergrößern bis 4K und mehr; lädt die Modelle (6,8 GB) beim ersten Start von huggingface.co; Bilder animieren (MP4 über die Werkzeug-App `ffmpeg`), dafür auf Wunsch weitere 7,9 GB; Haus im Bild als Gebäudemodell (IFC) ausgeben; Steuerung durch Claude |
| `praeco` | Programm | Bücher mit KI-Stimmen vertonen, lokal auf der eigenen AMD-Grafikkarte (etwa 8 GB) oder auf einem zweiten Rechner im Heimnetz (Saalburg: Rechenaufträge, Windows: gemeinsamer Ordner): DOCX, EPUB und Text einlesen, Sprecher zuordnen, Stimmen entwerfen, sprechen, nachhören, ausgeben als M4B, MP3, FLAC und WAV (über die Werkzeug-App `ffmpeg`); Rechenprogramme und Modelle aus der Werkzeug-App `ki`; Steuerung durch Claude |
| `planetcnc` | Programm | PlanetCNC TNG für Windows unter Wine (Wayland, ohne X11); PlanetCNC selbst nicht enthalten (Zip von planet-cnc.com in die Dokumente); hält Unterbrechungen auf, solange ein Fräsprogramm läuft; Netz nur zur eingetragenen Steuerung (TCP, UDP, Broadcast) |
| `zig` | Terminal | Zig 0.17.1 (Standard) und 0.16.0 (Compiler, Build-System, `zig cc`) zum Bauen und Testen auf dem Gerät, wählbar je Projekt (`.zig-version`); MCP-Werkzeuge für Claude (`zig_bauen`, `zig_test` …), ohne Internet; Werkzeug-App (andere Apps nutzen Zig mit `werkzeuge = zig >=1.1`, Zig 0.17.1 ab `>=2.0`) |
| `sol` | Terminal | Solaranlage lokal auswerten: nimmt die Werte eines open3e-Gateways per MQTT an (eingehend aus dem Heimnetz, Port 1883), zeigt Netz, Haus, Batterie und PV, führt einen Verlauf nach Jahren, Monaten und Tagen, rechnet eine Sonnenprognose und zeigt die Strompreise von Tibber; Dienst im Hintergrund, Claude kann Stand, Verlauf, Prognose und Preise abfragen (nur lesend), sendet nichts an die Anlage (Internet nur zu api.open-meteo.com und api.tibber.com) |

## Eine App hinzufügen oder ändern

**Vor dem Bauen [`PLATTFORM.md`](PLATTFORM.md) lesen**: was eine App auf Saalburg vorfindet
(Umgebung, Dateisystem, Sandbox, Wayland, GPU, Ton, Netz, Lebenszyklus, Claude-Anbindung,
Bibliotheken, Mindestversion).

**Nur öffentliche Apps.** Alles hier ist öffentlich – auch der Inhalt der fertigen Pakete
(bei Python-Programmen also der Quelltext). Private Programme gehören nicht in
dieses Repo: Sie baut Claude auf dem Mini-PC aus dem privaten Repo und legt sie in den lokalen
Katalog (`/daten/claude/katalog`, `app katalog …`), den der App-Store zusätzlich liest.


1. Ordner `apps/<kennung>/` mit `app.conf` (Pflicht: `kennung` = Ordnername, `version`) und
   ggf. Programmdateien. Erlaubt sind nur Dateien und Ordner (Namen aus Buchstaben, Ziffern,
   `. _ - +`; in Werkzeug-Apps mit `saalburg = 202611271230` oder neuer auch `@`, z. B. für npm),
   keine Links.
2. Für ein Update `version` erhöhen; das System nimmt nur neuere Versionen vom selben
   Herausgeber an.
3. Nach `main` bringen; der Ablauf „Katalog bauen“ erledigt den Rest.

Angaben in `app.conf`: `kennung`, `version`, `name` (höchstens 39 Bytes), `beschreibung` (höchstens
200 Bytes in UTF-8, Umlaute zählen doppelt; ohne `|`), `symbol`, `farbe`,
`art` (`terminal`, `web`, `programm`; `laufzeit` nur für die Laufzeit `chromium` des Herausgebers, `PLATTFORM.md` Abschnitt 21), `start` bzw. `url`, `reihe`, `netzwerk`, `gpu`, `ton`,
`ram_max` bzw. ab Saalburg 202611270915 der Bereich `ram_mindestens`, `ram_empfehlung`,
`ram_hoechstens` (Speichergrenze; den Wert wählt der Nutzer, `PLATTFORM.md` Abschnitt 4),
`ordner` (nur unter `/daten`), `steuerung = claude`, `verbindung` (MCP-Server),
`hintergrund = ja` (läuft weiter, wenn nicht zu sehen; abschaltbar in den Einstellungen),
`drucken = ja` (darf über Saalburg drucken, jeder Auftrag mit Bestätigung am Bildschirm; erst
ab Saalburg 202611230126, also mit `saalburg = 202611230126`),
`saalburg = JJJJMMTTHHMM` (Mindestversion von Saalburg in UTC, z. B. `202611211629`; ältere
Systeme zeigen „Braucht Saalburg vom …“ und installieren erst nach dem System-Update),
`kategorie` (**Pflicht**, genau eine von `Büro`, `Kommunikation`, `Medien`, `Einkaufen`, `Spiele`,
`Werkstatt`, `Entwicklung`, `System`, `Claude-Werkzeuge` – letztere nur mit `werkzeug = ja`;
danach ordnet Saalburg Übersicht, Einstellungen und Store, siehe `PLATTFORM.md` Abschnitt 2),
`schliessen_frist = 20` (Sekunden 1–120, die die App beim Beenden nach der Bitte zu schließen
bekommt, bevor `SIGTERM` kommt – z. B. für Windows-Programme unter Wine; erst ab Saalburg
202611261611, siehe PLATTFORM.md Abschnitt 8),
`kvm = ja` (darf virtuelle Maschinen mit QEMU und KVM starten; aus, bis der Nutzer es in den
Einstellungen einschaltet; Netz dann nur Internet, nie das LAN, also nicht zusammen mit
`netz_ziele` oder `netzwerk = lan:…`; QEMU stellt Saalburg nicht bereit – weder im System noch
als Werkzeug-App –, die App bringt es selbst im Paket mit, Beispiel `vm-laeufer`; siehe
`PLATTFORM.md` Abschnitt 17),
`kamera = ja` (darf die Kamera nutzen, `/dev/video*`; aus, bis der Nutzer es in den
Einstellungen einschaltet; kein Mikrofon; erst ab Saalburg 202611302023, siehe `PLATTFORM.md`
Abschnitt 4),
`webansicht = ja` (nur `art = programm`: darf HTML – z. B. Mails – in einer eingesperrten
Chromium-Ansicht im eigenen Fenster zeigen, ohne Skripte, Cookies und Netz; aus, bis der Nutzer es
in den Einstellungen einschaltet; erst ab der Version in `PLATTFORM.md` Abschnitt 22, Baustein
`beispiele/saalburg_webansicht.zig`),
`schluesseldienst = ja` (nur `art = programm`, für Programme mit eigenem Chromium: eigener
Schlüssel vom Schlüsseldienst des Systems, damit Cookies und Passwörter nicht mit Chromiums festem
Schlüssel im Profil liegen; steht im Installationsdialog; siehe `PLATTFORM.md` Abschnitt 10,
Mindestversion dort),
`auslagern = ja` (darf Rechenarbeit an einen gekoppelten Saalburg-Rechner geben – ein Programm
aus dem eigenen Paket, Dateien aus Paket und Datenordner, Ergebnis zurück in den Datenordner;
aus, bis der Nutzer es in den Einstellungen einschaltet; siehe `PLATTFORM.md` Abschnitt 20,
Mindestversion dort),
`laeufer = ja` (Läufer-App: läuft ohne Fenster nur, solange der Nutzer sie in den Einstellungen
freigibt; nur `art = terminal`, ohne Steuerung, Verbindung, Fernzugriff, Ordner, Netzlaufwerk;
siehe `PLATTFORM.md` Abschnitt 18),
`dienst = exec /daten/apps/<kennung>/aktuell/<datei> dienst` (App-Dienst: läuft dauerhaft ohne
Fenster, startet mit Saalburg, nach einem Absturz neu; gleiche Rechte wie die App; nur
`art = terminal` oder `programm`, nicht mit `laeufer`, Kennung höchstens 24 Zeichen; siehe
`PLATTFORM.md` Abschnitt 8),
`netz_eingang = mqtt:tcp:1883 (Beschreibung)` (Verbindungen aus dem Heimnetz auf diesen Port,
nur von privaten Adressen; höchstens 4, Port über 1024) und
`netz_internet = api.example.com, api.example.org:8443` (Internet nur zu diesen Namen, über
Saalburgs Proxy, nur TLS) – beide nicht mit `netzwerk = ja` oder `kvm`; siehe `PLATTFORM.md`
Abschnitt 16),
`werkzeug = ja` (Werkzeug-App: andere Apps dürfen ihr installiertes Paket nutzen),
`werkzeuge = zig, wine =11.0-1, bau >=2.0` (Werkzeuge anderer Apps, höchstens 4; Saalburg blendet
das installierte Paket der Werkzeug-App nur lesbar und ausführbar ein, Pfad in
`$SAALBURG_WERKZEUG_<KENNUNG>`; `=` bindet genau diese Version, `>=` verlangt mindestens diese;
beides erst ab Saalburg 202611261611, siehe `PLATTFORM.md` Abschnitt 19),
`modelle = huggingface.co` (nur mit `werkzeug = ja`: Saalburg lädt auf Wunsch große Dateien aus
der Liste `modelle.conf` im Paket, einmal je Rechner; Abschnitt 19),
`laufzeit = chromium >=<version>` (nur Web-Apps: Mindestversion der Laufzeit Chromium; ohne
Angabe die installierte; siehe `PLATTFORM.md` Abschnitt 21).

Für die Store-Seite (nicht im Paket) optional `store/<kennung>/`:
`info.conf` (`kategorie` – wenn angegeben, wie in der `app.conf` –, `empfohlen = ja`), `text.txt` (lange Beschreibung, höchstens
1200 Zeichen – hier zählt ein Umlaut einfach –, ohne `|`) und bis zu 4 Bildschirmfotos `*.png` (je höchstens 2 MB, alphabetisch). Sie
kommen mit Prüfsumme in den signierten Katalog; ältere Saalburg-Versionen überspringen diese
Zeilen.
### Große Pakete und Werkzeug-Apps

Für Werkzeuge wie Zig oder Wine (Hunderte MB, über 20 000 Dateien):

- **`apps/<kennung>/entpacken.conf`**: Archive, die nicht als einzelne Dateien in Git gehören,
  je Zeile `entpacken = <datei im App-Ordner oder https-Adresse> sha256=<hex> [aus=<ordner im
  archiv>] [nach=<ordner im paket>]`. „Katalog bauen“ prüft die SHA-256 und entpackt den Inhalt
  ins Paket (nur Dateien und Ordner, Namen wie oben; Links lehnt es ab). Ein Archiv aus dem
  App-Ordner kommt selbst nicht ins Paket. Beispiel: `apps/zig/`. Archive über 90 MB (GitHub nimmt
  höchstens 100 MB je Datei) liegen in Teilen `<archiv>.1` … `<archiv>.N` daneben, mit `teile=N`
  in der Zeile; die SHA-256 gilt für das zusammengesetzte Archiv (Beispiel: `apps/chromium/`).
- **Komprimiertes Paket (OSAPP2)**: Wird das Paket größer als 90 MB oder hat es mehr als 20 000
  Einträge, baut der Katalog es mit zstd (bis 100 000 Einträge, entpackt bis 4 GB). Signiert
  sind die komprimierten Bytes und der entpackte Inhalt; Saalburg entpackt bei der Installation
  ohne Rechte und vergleicht das Ergebnis mit der Signatur. Solche Apps brauchen die
  Mindestversion `saalburg = 202611261611` (oder neuer, `PLATTFORM.md` Abschnitt 13).
- **Release-Anhang**: Pakete über 90 MB und alle Werkzeug-Apps (`werkzeug = ja`) legt der Ablauf
  nicht in den Zweig `veroeffentlicht`, sondern als Anhang eines Releases `<kennung>-<version>`
  ab (bis 2 GB). Der Katalog führt Adresse, Größe und SHA-256 wie sonst; `anhaenge.txt` im Zweig
  listet alle. Eine veröffentlichte Version ist unveränderlich: Ändert sich der Inhalt, muss
  `version` steigen.
- **Quell-Archiv** (`apps/<kennung>/quelltext.conf`; Werkzeug-Apps und Apps, die fremde Software
  mitbringen, z. B. `vm-laeufer` mit eigenem QEMU – das Paket einer App mit `quelltext.conf` liegt
  immer als Release-Anhang): enthält eine App fremde
  Software unter einer Copyleft-Lizenz (z. B. GPL), nennt sie je Zeile eine Datei ihres Quelltexts:
  `datei = <pfad im archiv> <https-adresse> sha256=<hex> [spiegel=<https-adresse>]` (Bauanleitungen,
  Patches, Original-Archive, Go-Module). „Katalog bauen“ lädt jede Datei, prüft die SHA-256 (bei
  Fehlern der Spiegel) und legt alles mit der Quellenliste (`QUELLEN.md`) als
  `<kennung>-<version>-quelltext.tar.xz` neben das Paket ins Release; lokal prüfen:
  `python3 werkzeug/katalog_bauen.py --quelltext apps/<kennung> /tmp/q.tar.xz`. Die Quellenliste (Paket, Version,
  Lizenz, Bezugsquelle, Angebot) liegt als `QUELLEN.txt` im Paket, Lizenztexte unter `LIZENZEN/`.
- **Versionsbindung**: Bindet eine App ein Werkzeug mit `=<version>`, bleibt diese Version als
  weitere `app`-Zeile im Katalog, auch wenn das Werkzeug neuer ist (sie muss als Release-Anhang
  veröffentlicht sein). Auf dem Gerät hält Saalburg sie vor, solange eine App sie bindet.

### Web-Apps im Saalburg-Aussehen (`aussehen.css`)

Eine Web-App kann `aussehen.css` (optional `aussehen.js`) im Ordner `apps/<kennung>/`
mitbringen. Saalburg legt es mit seinem zentralen `saalburg.css` als Erweiterung ohne Rechte
über die Seiten der App (abschaltbar in den Einstellungen: „An Saalburg angleichen“).

Regel, damit alle Apps gleich aussehen: **Farben und Schriften kommen nur von Saalburg.**
`aussehen.css` ordnet die Elemente bzw. CSS-Variablen der Seite den Variablen aus
`saalburg.css` zu (`var(--saalburg-grund)`, `--saalburg-karte`, `--saalburg-text`,
`--saalburg-akzent` …; Schrift: `var(--saalburg-schrift-text)` für Fließtext,
`var(--saalburg-schrift-fest)` für Code). Nicht erlaubt und vom Katalog abgewiesen:
eigene Farbwerte (`#…`, `rgb()`, `hsl()`, Farbnamen), eigene Schriften (`font-family` mit
Namen, `@font-face`) und `@import`. Erlaubt: `transparent`, `currentColor`, allgemeine
Schriftfamilien als Rückfall in `var()`, `color-mix()` aus Saalburg-Variablen.
Prüfen ohne Schlüssel: `python3 werkzeug/katalog_bauen.py --pruefen` (läuft auch bei jedem
Pull Request).

Jede App läuft in ihrer eigenen Sandbox (eigene Kennung, Landlock, cgroup, seccomp).
Ist eine App 10 s nicht zu sehen, friert Saalburg sie ein und lagert sie später aus;
beim Ausschalten bekommt sie SIGTERM und bis zu 12 s, um ihren Stand zu speichern.

## System-Updates

Saalburg aktualisiert sich selbst übers Netz (`app system aktualisieren`, mit Bestätigung am
Bildschirm). Das System wird in inhaltsabhängige Teile zerlegt (im Mittel ~1 MB); im Zweig
`system` liegen sie unter `teile/<sha256>`, dazu `eingang/manifest.txt`. Der Ablauf
„System freigeben“ prüft alle Teile und signiert das Manifest (`system/aktuell.osm` im Zweig
`veroeffentlicht`). Der Mini-PC lädt nur die Teile, die er noch nicht hat. Das sind fertige
Programme, keine Quelltexte; der Quelltext von Saalburg bleibt privat.

## Quellenlisten (fremde Software)

Saalburg und manche Apps enthalten fremde Software (Linux-Kernel, Pakete von Alpine Linux,
Firmware). Zu jedem System-Update liegt im Zweig `system` unter `quellen/<version>/` eine
automatisch erzeugte Quellenliste (`QUELLEN.md`, maschinenlesbar `quellen.json`): jedes Paket
mit Version, Lizenz, Bezugsquelle des Quelltexts (Alpine-aports-Commit mit Bauanleitung und
Patches, Original-Archive mit SHA-512) und ein schriftliches Angebot, den Quelltext auf Anfrage
bereitzustellen. Werkzeug-Apps mit fremder Software bringen ihre Liste als `QUELLEN.txt` im Paket
mit (Quell-Archiv siehe `quelltext.conf`). **Anfragen zum Quelltext bitte als Issue in diesem
Repository.**

### Claude-Werkzeuge (`node`, `ffmpeg`, `java`, `gh`)

Werkzeug-Apps für Claude (Kategorie „Claude-Werkzeuge“): Programme aus Paketen von Alpine Linux,
die Claude nach Freigabe durch den Nutzer im Terminal nutzt. Gebaut werden sie im privaten
Saalburg-Repo (eigenständig: alle Bibliotheken außer musl im Paket, nur Mindestversion
`saalburg = 202611271230`, kein Neubau je System-Update) und per Pull Request hierher übernommen:
`app.conf`, `LIESMICH.txt`, `QUELLEN.txt` und `LIZENZEN/` lesbar in Git, der Rest als
`<kennung>-<version>.tar.xz` mit `entpacken.conf` (Kommentar `# inhalt = …` für den Vergleich beim
nächsten Bau), Quell-Archiv über `quelltext.conf`, Store-Seite unter `store/<kennung>/`. Neubau
derselben Upstream-Version erhöht die Revision (`8.1.3.0` → `8.1.3.0.1`). Nicht von Hand ändern.

## Signierschlüssel

Der geheime Schlüssel liegt nur als GitHub-Secret `OSAPP_SCHLUESSEL` im Repo; der Ablauf prüft,
dass er zu `schluessel/saalburg-katalog.pub` passt. System-Updates signiert er mit eigenem
Vorsatz; Saalburg nimmt sie nur mit diesem mitgelieferten Schlüssel an, nie mit später vertrauten. Formate: `werkzeug/katalog_bauen.py`.

## Testpakete für den Testplatz

Der Ablauf „Testpaket“ (`.github/workflows/testplatz.yml`) baut auf den Kommentar `/testplatz`
im Pull Request ein Testpaket (`.ostest`, Kopf `OSTEST1`) und legt es im Zweig `testplatz` ab.
Signiert wird mit dem eigenen Secret `TESTPLATZ_SCHLUESSEL`; den Schlüssel erzeugt Saalburg
selbst (Übersicht → Testplatz → Testschlüssel). Saalburg vertraut ihm nur auf dem Testplatz, nie
für Installationen. Nur Kommentare des Eigentümer-Kontos, keine Forks; aus dem PR wird nichts
ausgeführt. Werkzeug: `werkzeug/testpaket.py`. Nutzung für App-Chats: `PLATTFORM.md`, Abschnitt 15.
