#!/usr/bin/python3
"""Theatrum – Prime Video im eigenen Fenster für Saalburg.

Startet das Chromium für glibc aus dem Paket (Loader und Bibliotheken liegen daneben, nichts
davon im System) im App-Modus, ohne Tabs und Adresszeile, und hält es über eine private
DevTools-Pipe:
- Jede Seite, die das Fenster laden will, geht durch adressen.py. Prime Video und Amazons
  Anmeldung öffnen, alles andere wird abgebrochen und an Saalburgs Leiste gegeben („im Browser
  öffnen“). Neue Tabs und Popups gibt es nicht, ihr Ziel öffnet im selben Fenster.
- Widevine lädt widevine.py erst nach „Ja“ am Bildschirm von Google.
- Claude (mcp_server.py) kommt nur über $SAALBURG_APP_SOCKET und steuerung.py heran.

Protokoll: $HOME/theatrum.log und $HOME/chromium.log, ohne Adressen und Kontodaten.
"""
import base64
import json
import math
import os
import queue
import shutil
import signal
import socket
import string
import subprocess
import sys
import threading
import time

PAKET = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PAKET)
import adressen  # noqa: E402
import aussehen  # noqa: E402
import browserstand  # noqa: E402
import cdp  # noqa: E402
import steuerung  # noqa: E402
import widevine  # noqa: E402

HOME = os.environ["HOME"]
PROFIL = os.path.join(HOME, "profil")
HINWEIS_PROFIL = os.path.join(HOME, ".cache", "hinweis-profil")  # leer, nur für hinweis.html
SCHLUESSEL = "/usr/lib/osproto/chromium-profil"  # Programm von Saalburg (musl)
GLIBC = os.path.join(PAKET, "glibc")
CHROMIUM = os.path.join(PAKET, "chromium", "chromium")
WIDEVINE_PRUEFEN = 7 * 86400  # so oft nach einer neuen Widevine-Version sehen
# Platzhalter bis zur eigenen Seite; about:blank nimmt Chromium im App-Modus nicht an (Tabs!)
LEER = "data:text/html,Theatrum"
WELT = "theatrum"             # eigene JavaScript-Welt, für die Seite unsichtbar

# Läuft in jeder Seite in der eigenen Welt: Links, die einen neuen Tab öffnen würden, bleiben im
# Fenster; Amazons Shop-Kopf und -Fuß (Warenkorb, Suche im Shop …) sind auf den Seiten von Prime
# Video ausgeblendet. Ändert Amazon die Namen, sind sie wieder zu sehen, sonst nichts.
IM_FENSTER = """addEventListener('click', e => {
  const a = e.composedPath().find(x => x instanceof HTMLAnchorElement && x.href);
  if (a && a.target && a.target !== '_self') a.target = '_top';
}, true);
if (self === top && /^(\\/-\\/[a-z]{2})?\\/(gp\\/video|video|amazon-video)(\\/|$)/i.test(location.pathname)) {
  const f = () => {
    if (!document.documentElement) return requestAnimationFrame(f);
    const s = document.createElement('style');
    s.textContent = '#navbar-main,#navbar,#nav-top,#navFooter,#skiplink,#shortcut-menu,.nav-assistant{display:none!important}html,body,#a-page{min-width:0!important}';
    document.documentElement.append(s);
  };
  f();
}"""


# Hinweis am unteren Rand der Prime-Video-Seiten, bis „Später“ (gilt bis zum nächsten Start).
WARNUNG = """(d => {
  const video = /^(\\/-\\/[a-z]{2})?\\/(gp\\/video|video|amazon-video)(\\/|$)/i;
  if (self !== top || !video.test(location.pathname)) return;
  const zeigen = () => {
    if (!document.body) return requestAnimationFrame(zeigen);
    if (document.getElementById('theatrum-warnung') || sessionStorage.getItem('theatrum-spaeter') === d.start) return;
    const h = document.createElement('div');
    h.id = 'theatrum-warnung';
    h.style.cssText = 'all:initial;position:fixed;left:0;right:0;bottom:0;z-index:2147483647';
    const w = h.attachShadow({mode: 'closed'}), z = document.createElement('div'), t = document.createElement('span'),
      k = document.createElement('button'), s = document.createElement('style');
    s.textContent = d.css; t.textContent = d.text; k.textContent = 'Später';
    k.onclick = () => { sessionStorage.setItem('theatrum-spaeter', d.start); h.remove(); };
    z.setAttribute('role', 'status'); z.append(t, k); w.append(s, z); document.body.append(h);
  };
  zeigen();
})"""


def warnung_skript(eigene, neue, farben):
    css = string.Template(
        "div{display:flex;align-items:center;gap:16px;padding:10px 16px;font:15px/1.4 sans-serif;"
        "background:$karte;color:$text_hell;border-top:2px solid $warnung}span{flex:1}"
        "button{font:inherit;padding:6px 14px;border-radius:9px;border:1px solid $rahmen;"
        "background:$flaeche_hoch;color:$text;cursor:pointer}").substitute(farben)
    text = (f"Sicherheitsupdate für den Browser in Theatrum: {neue} (hier läuft {eigene}). "
            "Bitte Theatrum aktualisieren oder von Claude neu bauen lassen.")
    return WARNUNG + "(" + json.dumps({"css": css, "text": text, "start": str(int(time.time()))}) + ")"


def _protokoll(name):
    pfad = os.path.join(HOME, name)
    try:
        if os.path.getsize(pfad) > 1 << 20:
            os.replace(pfad, pfad + ".1")
    except OSError:
        pass
    return open(pfad, "a", buffering=1, encoding="utf-8")


LOG = None


def log(text):
    LOG.write(time.strftime("%Y-%m-%d %H:%M:%S ") + text + "\n")


def version_chromium():
    with open(os.path.join(PAKET, "VERSION-CHROMIUM"), encoding="ascii") as f:
        return f.read().strip()


def saalburg(*args):
    """Dienst der Oberfläche; ohne ihn (Entwicklung) passiert nichts."""
    try:
        subprocess.run(["saalburg", *args], timeout=10, stdin=subprocess.DEVNULL,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
    except (OSError, subprocess.TimeoutExpired):
        pass


def schluessel_bereit():
    """Vor jedem Start von Chromium mit PROFIL, solange keines damit läuft: Saalburg schlüsselt
    vorhandene Anmeldungen auf den eigenen Schlüssel der App um (PLATTFORM.md, Abschnitt 10).
    False: Chromium darf mit diesem Profil nicht starten, es würde die Anmeldungen verwerfen."""
    try:
        # Umgebung der App, ohne das LD_LIBRARY_PATH aus umgebung(): das Programm ist aus dem System.
        e = {k: v for k, v in os.environ.items() if k != "LD_LIBRARY_PATH"}
        rc = subprocess.run([SCHLUESSEL, "schluessel", PROFIL], env=e, stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False).returncode
    except OSError as f:
        log(f"Schlüsseldienst: {type(f).__name__}")
        return False
    if rc:
        log(f"Schlüsseldienst: Rückgabe {rc}")
    return rc in (0, 1)  # 1: Umzug ging nicht, starten ist trotzdem erlaubt


def umgebung():
    behalten = ("HOME", "USER", "LOGNAME", "XDG_RUNTIME_DIR", "TMPDIR", "PATH", "TZ",
                "WAYLAND_DISPLAY",
                "DBUS_SESSION_BUS_ADDRESS")  # nur der Schlüsseldienst, kein allgemeiner D-Bus
    e = {k: os.environ[k] for k in behalten if k in os.environ}
    e.update({
        "LD_LIBRARY_PATH": f"{GLIBC}/lib",
        "LIBGL_DRIVERS_PATH": f"{GLIBC}/lib/dri",
        "GBM_BACKENDS_PATH": f"{GLIBC}/lib/gbm",
        "__EGL_VENDOR_LIBRARY_DIRS": f"{GLIBC}/share/glvnd/egl_vendor.d",
        "GCONV_PATH": f"{GLIBC}/lib/gconv",
        "GSETTINGS_SCHEMA_DIR": f"{GLIBC}/share/glib-2.0/schemas",
        "GSETTINGS_BACKEND": "memory",
        "GIO_MODULE_DIR": f"{GLIBC}/lib/keine-gio-module",
        "XDG_CONFIG_HOME": f"{HOME}/.config",
        "XDG_CACHE_HOME": f"{HOME}/.cache",
        "LANG": "C.UTF-8", "LANGUAGE": "de",
    })
    return e


def einstellungen_schreiben(skalierung):
    """Einstellungen im Profil: Rahmen von Saalburg, keine Passwörter speichern (Theatrum braucht
    nur Cookies, die der Schlüsseldienst schützt), keine Frage nach der letzten Sitzung, Zoom wie
    Saalburg."""
    ordner = os.path.join(PROFIL, "Default")
    os.makedirs(ordner, mode=0o700, exist_ok=True)
    pfad = os.path.join(ordner, "Preferences")
    try:
        with open(pfad, encoding="utf-8") as f:
            p = json.load(f)
        if not isinstance(p, dict):
            p = {}
    except (OSError, ValueError):
        p = {}

    def setze(name, wert):
        teile = name.split(".")
        o = p
        for t in teile[:-1]:
            if not isinstance(o.get(t), dict):
                o[t] = {}
            o = o[t]
        o[teile[-1]] = wert

    setze("browser.custom_chrome_frame", False)
    setze("credentials_enable_service", False)
    setze("credentials_enable_autosignin", False)
    setze("profile.password_manager_enabled", False)
    setze("autofill.profile_enabled", False)
    setze("autofill.credit_card_enabled", False)
    setze("profile.exit_type", "Normal")
    setze("profile.exited_cleanly", True)
    setze("download.default_directory", os.path.join(HOME, "Dokumente"))
    setze("intl.accept_languages", "de-DE,de,en-US,en")
    setze("partition.default_zoom_level", {"x": math.log(skalierung) / math.log(1.2)})
    neu = pfad + ".theatrum"
    with open(neu, "w", encoding="utf-8") as f:
        json.dump(p, f)
    os.replace(neu, pfad)


def eigene_seite(name, farben):
    with open(os.path.join(PAKET, name), encoding="utf-8") as f:
        seite = string.Template(f.read()).substitute(farben)
    return "data:text/html;charset=utf-8;base64," + base64.b64encode(seite.encode()).decode()


class Fenster:
    """Ein Chromium-Lauf mit genau einem Fenster."""

    def __init__(self, url, frei=False, profil=PROFIL):
        self.frei = frei              # Theatrums eigene Seite: keine Adressprüfung nötig
        self.haupt = None             # Sitzung der Hauptseite
        self.haupt_ziel = None
        self.sitzungen = {}           # Sitzung -> Ziel (targetId)
        self.bereit = threading.Event()
        self.antworten = queue.Queue()
        self._gemeldet = ("", 0.0)
        self._gesteuert = False
        self.neuer_browser = None
        self._ziel = url
        args = [CHROMIUM, f"--app={LEER if frei else url}", f"--user-data-dir={profil}",
                "--ozone-platform=wayland", "--class=theatrum",
                "--remote-debugging-pipe", "--disable-blink-features=AutomationControlled",
                "--no-first-run", "--no-default-browser-check", "--hide-crash-restore-bubble",
                "--disable-component-update", "--disable-background-networking",
                "--disable-breakpad", "--disable-sync",
                "--password-store=" + ("gnome-libsecret" if profil == PROFIL else "basic"),
                "--lang=de", "--force-dark-mode",
                "--disable-features=Translate,MediaRouter,DbusSecretPortal,Vulkan,GlobalMediaControls"]
        env = umgebung()
        if profil != PROFIL:
            # Hängt der Schlüsseldienst, würde sonst auch das Hinweisfenster auf ihn warten.
            env["DBUS_SESSION_BUS_ADDRESS"] = "disabled:"
        self.b = cdp.Browser(args, env, _protokoll("chromium.log"), self._ereignis)
        # Neue Seiten hält Chromium an, bis Theatrum ihre Schranke gesetzt hat.
        try:
            self.b.rufen("Target.setAutoAttach", {
                "autoAttach": True, "waitForDebuggerOnStart": True, "flatten": True,
                "filter": [{"type": "page"}]}, zeit=60)
        except cdp.CdpFehler:
            self.beenden(0)  # sonst bliebe ein hängender Browser ohne Theatrum zurück
            raise
        threading.Thread(target=self._erste_seite, daemon=True).start()

    def _erste_seite(self):
        """Startet der Netzdienst von Chromium unter Last neu, geht die erste Seite verloren und
        das Fenster bliebe leer: dann noch einmal öffnen."""
        self.bereit.wait(120)
        warten = 0 if self.frei else 10
        for _ in range(8):
            time.sleep(warten)
            warten = 10
            try:
                if self.adresse() not in ("", "about:blank", LEER):
                    return
                if not self.frei:
                    log("Erste Seite nicht angekommen, öffne sie noch einmal")
                self.oeffnen(self._ziel)
            except cdp.CdpFehler:
                if self.b.zu:
                    return

    # --- Ereignisse ---
    def _ereignis(self, m, p, sitzung):
        try:
            if m == "Target.attachedToTarget":
                self._neue_seite(p["sessionId"], p["targetInfo"])
            elif m == "Target.detachedFromTarget":
                self.sitzungen.pop(p["sessionId"], None)
            elif m == "Fetch.requestPaused":
                self._anfrage(p, sitzung)
            elif m == "Page.frameNavigated" and sitzung == self.haupt:
                self._angekommen(p["frame"])
            elif m == "Runtime.bindingCalled" and p.get("name") == "theatrum" and self.frei:
                self.antworten.put(p.get("payload"))
        except cdp.CdpFehler as e:
            if not self.b.zu:
                log(f"Steuerkanal: {e}")

    def _neue_seite(self, s, info):
        self.sitzungen[s] = info["targetId"]
        haupt = self.haupt is None
        if haupt:
            self.haupt, self.haupt_ziel = s, info["targetId"]
            self.b.rufen("Page.enable", {}, s)
            if self.frei:
                self.b.rufen("Runtime.enable", {}, s)
                self.b.rufen("Runtime.addBinding", {"name": "theatrum"}, s)
            else:
                self.b.rufen("Page.addScriptToEvaluateOnNewDocument", {
                    "source": IM_FENSTER, "worldName": WELT, "runImmediately": True}, s)
        # Service Worker lieferten Seiten sonst an der Schranke (Fetch) vorbei.
        self.b.rufen("Network.enable", {"maxTotalBufferSize": 0, "maxResourceBufferSize": 0}, s)
        self.b.rufen("Network.setBypassServiceWorker", {"bypass": True}, s)
        self.b.rufen("Fetch.enable", {"patterns": [
            {"urlPattern": "*", "resourceType": "Document", "requestStage": "Request"}]}, s)
        self.b.rufen("Runtime.runIfWaitingForDebugger", {}, s)
        if haupt:
            self.bereit.set()
        else:
            # Ein Tab, der nichts lädt (about:blank), hat hier nichts verloren.
            t = threading.Timer(5, self._schliessen, (info["targetId"],))
            t.daemon = True
            t.start()

    def _schliessen(self, ziel):
        try:
            self.b.rufen("Target.closeTarget", {"targetId": ziel})
        except cdp.CdpFehler:
            pass  # schon zu

    def _anfrage(self, p, s):
        url = p["request"]["url"]
        neben = s != self.haupt
        rahmen = not neben and p["frameId"] != self.haupt_ziel
        art = adressen.ZEIGEN if rahmen or self.frei else adressen.einordnen(url)
        if not neben and art == adressen.ZEIGEN:
            self.b.rufen("Fetch.continueRequest", {"requestId": p["requestId"]}, s)
            return
        self.b.rufen("Fetch.failRequest", {"requestId": p["requestId"], "errorReason": "Aborted"}, s)
        if art == adressen.DRAUSSEN:
            self._nach_draussen(url)
        else:
            self._umleiten(adressen.START if art == adressen.STARTSEITE else url)
        if neben:
            self._schliessen(self.sitzungen.get(s, ""))

    def _angekommen(self, rahmen):
        """Zweite Schranke: Was trotz der ersten im Fenster gelandet ist, geht wieder weg."""
        url = rahmen["url"]
        if self.frei or rahmen.get("parentId") or not url.startswith(("http:", "https:")):
            return
        art = adressen.einordnen(url)
        if art != adressen.ZEIGEN:
            log("Seite außerhalb von Prime Video wieder geschlossen")
            if art == adressen.DRAUSSEN:
                self._nach_draussen(url)
            self._umleiten(adressen.START)

    def _umleiten(self, url):
        """Aus einem Ereignis heraus öffnen: Page.navigate antwortet erst, wenn _anfrage die neue
        Seite durchgelassen hat – das ginge im selben Thread nie."""
        def tun():
            try:
                self.oeffnen(url)
            except cdp.CdpFehler as e:
                if not self.b.zu:
                    log(f"Steuerkanal: {e}")
        threading.Thread(target=tun, daemon=True).start()

    def _nach_draussen(self, url):
        if not url.startswith(("https://", "http://")):
            return
        jetzt = time.monotonic()
        if self._gemeldet[0] == url and jetzt - self._gemeldet[1] < 3:
            return
        self._gemeldet = (url, jetzt)
        log("Adresse außerhalb von Prime Video an Saalburgs Leiste gegeben")
        threading.Thread(target=saalburg, args=("link", url), daemon=True).start()

    # --- für Steuerung und Ablauf ---
    def cdp(self, methode, parameter):
        ende = time.monotonic() + 15
        while True:
            try:
                return self.b.rufen(methode, parameter, self.haupt)
            except cdp.CdpFehler as e:
                # Zwischen zwei Seiten gibt es kurz keine aktive
                if "Not attached to an active page" not in str(e) or time.monotonic() > ende:
                    raise
            time.sleep(0.3)

    def adresse(self):
        h = self.cdp("Page.getNavigationHistory", {})
        return h["entries"][h["currentIndex"]]["url"]

    def js(self, ausdruck):
        """In der eigenen Welt der Hauptseite auswerten: die Seite merkt davon nichts."""
        w = self.cdp("Page.createIsolatedWorld", {"frameId": self.haupt_ziel, "worldName": WELT})
        r = self.cdp("Runtime.evaluate", {"expression": ausdruck, "contextId": w["executionContextId"],
                                          "returnByValue": True, "userGesture": True})
        if "exceptionDetails" in r:
            raise cdp.CdpFehler("Skriptfehler auf der Seite")
        return r["result"].get("value")

    def oeffnen(self, url):
        self.cdp("Page.navigate", {"url": url})

    def infos(self):
        wv = widevine.installiert(PROFIL)
        i = {"browser": version_chromium(), "widevine": wv[0] if wv else "nicht geladen"}
        if self.neuer_browser:
            i["sicherheitsupdate"] = f"Browser {self.neuer_browser} verfügbar: Theatrum neu bauen"
        return i

    def warnen(self, neue, farben):
        """Hinweis auf der offenen und jeder weiteren Seite."""
        self.neuer_browser = neue
        self.cdp("Page.addScriptToEvaluateOnNewDocument", {
            "source": warnung_skript(version_chromium(), neue, farben), "worldName": WELT,
            "runImmediately": True})

    def gesteuert(self, an):
        """Während Claude steuert, sagt der Browser das den Seiten (navigator.webdriver)."""
        if an != self._gesteuert:
            self.cdp("Emulation.setAutomationOverride", {"enabled": an})
            self._gesteuert = an

    def beenden(self, frist=8):
        if self.b.prozess.poll() is None:
            try:
                self.b.rufen("Browser.close", zeit=3)
            except cdp.CdpFehler:
                pass
            if self.b.prozess.wait(frist) is None:
                log("Browser reagiert nicht, beende ihn hart")
        try:
            os.killpg(self.b.prozess.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        self.b.prozess.wait()


class Theatrum:
    def __init__(self):
        self.fenster = None
        self.steuerbar = False
        self.ende = False
        self.sperre = threading.Lock()

    # --- Widevine ---
    def widevine_holen(self, fortschritt=None):
        info = widevine.update_abfragen(version_chromium())
        da = widevine.installiert(PROFIL)
        if not da or da[0] != info["version"]:
            daten = widevine.laden(info, fortschritt)
            widevine.ablegen(widevine.crx3_pruefen(daten), PROFIL, info["version"])
            log(f"Widevine {info['version']} geladen, SHA-256 und Signaturen gültig")
        with open(os.path.join(PROFIL, "widevine-geprueft"), "w", encoding="ascii") as f:
            f.write(str(int(time.time())))
        return info["version"]

    def widevine_auffrischen(self):
        """Der Nutzer hat zugestimmt: ab und zu nach einer neuen Version sehen. Sie gilt ab dem
        nächsten Start."""
        try:
            if time.time() - os.path.getmtime(os.path.join(PROFIL, "widevine-geprueft")) < WIDEVINE_PRUEFEN:
                return
        except OSError:
            pass
        time.sleep(60)  # erst die App, dann das
        try:
            self.widevine_holen()
        except Exception as e:  # noqa: BLE001 – die vorhandene Version bleibt
            log(f"Widevine-Prüfung: {type(e).__name__}")

    def browser_pruefen(self, farben):
        neue = browserstand.neuer(version_chromium(), HOME)
        if neue:
            log(f"Sicherheitsupdate für den Browser: {neue}")
            try:
                self.fenster.warnen(neue, farben)
            except cdp.CdpFehler as e:
                log(f"Warnung nicht gezeigt: {e}")
            saalburg("melden", "Theatrum", f"Sicherheitsupdate für den Browser: {neue}")

    def gesperrt(self, farben):
        """Kein Schlüssel, also kein Chromium mit PROFIL: Hinweis in einem leeren Profil zeigen,
        bis der Nutzer das Fenster schließt."""
        saalburg("melden", "Theatrum", "Anmeldungen gesperrt. Bitte Saalburg neu starten.")
        os.makedirs(HINWEIS_PROFIL, mode=0o700, exist_ok=True)
        self.fenster = Fenster(eigene_seite("hinweis.html", farben), frei=True, profil=HINWEIS_PROFIL)
        self.fenster.b.prozess.wait()

    def frage(self, farben):
        """„Widevine herunterladen?“ – False, wenn der Nutzer das Fenster schließt."""
        f = self.fenster = Fenster(eigene_seite("frage.html", farben), frei=True)
        antwort = None
        while antwort not in ("ja", "nein"):
            if f.b.zu or f.b.prozess.poll() is not None:
                return False
            try:
                antwort = f.antworten.get(timeout=0.5)
            except queue.Empty:
                pass
        log(f"Widevine herunterladen? {antwort}")

        def zeige(text, art=""):
            f.cdp("Runtime.evaluate", {"expression": f"zeige({json.dumps(text)},{json.dumps(art)})"})

        try:
            if antwort == "ja":
                letzter = [-1]

                def fortschritt(n, gesamt):
                    p = 100 * n // gesamt
                    if p // 5 != letzter[0]:
                        letzter[0] = p // 5
                        zeige(f"Lade … {p} %")
                try:
                    v = self.widevine_holen(fortschritt)
                    zeige(f"Widevine {v} ist da. Prime Video startet …", "gut")
                    time.sleep(1.2)
                except cdp.CdpFehler:
                    raise
                except Exception as e:  # noqa: BLE001 – jede Störung dem Nutzer zeigen
                    log(f"Widevine: {e!r}")
                    zeige(f"Das ging nicht: {e}. Prime Video startet ohne Widevine; Theatrum "
                          "fragt beim nächsten Start wieder.", "fehler")
                    time.sleep(8)
            else:
                time.sleep(4)
        except cdp.CdpFehler:
            return False  # Fenster währenddessen geschlossen
        with self.sperre:
            if self.ende:
                return False
        f.beenden()
        return True

    # --- Steuerung durch Claude ---
    def dienst(self):
        pfad = os.environ.get("SAALBURG_APP_SOCKET")
        if not pfad:
            return
        try:
            os.unlink(pfad)
        except FileNotFoundError:
            pass
        s = socket.socket(socket.AF_UNIX)
        alt = os.umask(0o177)
        try:
            s.bind(pfad)
        finally:
            os.umask(alt)
        s.listen(2)

        def annehmen():
            while True:
                c, _ = s.accept()
                threading.Thread(target=self._bedienen, args=(c,), daemon=True).start()
        self._verbunden = 0
        threading.Thread(target=annehmen, daemon=True).start()

    def _bedienen(self, c):
        with self.sperre:
            self._verbunden += 1
        try:
            with c, c.makefile("rb") as r:
                while zeile := r.readline(1 << 16):
                    c.sendall(json.dumps(self._befehl(zeile), ensure_ascii=False).encode() + b"\n")
        except OSError:
            pass
        finally:
            with self.sperre:
                self._verbunden -= 1
                letzter = self._verbunden == 0
            if letzter and self.steuerbar:
                try:
                    self.fenster.gesteuert(False)
                except cdp.CdpFehler:
                    pass

    def _befehl(self, zeile):
        if not self.steuerbar:
            return {"fehler": "Theatrum startet noch oder fragt gerade nach Widevine – das entscheidet der Nutzer."}
        try:
            m = json.loads(zeile)
            self.fenster.gesteuert(True)
            return {"ergebnis": steuerung.Steuerung(self.fenster).ausfuehren(m["befehl"], m.get("argumente") or {})}
        except steuerung.Abgelehnt as e:
            return {"fehler": str(e)}
        except cdp.CdpFehler as e:
            return {"fehler": f"Browser: {e}"}
        except Exception as e:  # noqa: BLE001 – ein falscher Aufruf darf die App nicht treffen
            log(f"Steuerung: {type(e).__name__}")
            return {"fehler": f"Aufruf fehlgeschlagen ({type(e).__name__})"}

    # --- Ablauf ---
    def bei_signal(self, _nr, _rahmen):
        # Nicht im Signal selbst warten: der Hauptthread könnte die Sperren halten.
        threading.Thread(target=self.schluss, daemon=True).start()

    def schluss(self):
        with self.sperre:
            if self.ende:
                return
            self.ende = True
        if self.fenster:
            self.fenster.beenden()
        os._exit(0)

    def laufen(self):
        signal.signal(signal.SIGTERM, self.bei_signal)
        signal.signal(signal.SIGHUP, self.bei_signal)
        signal.signal(signal.SIGINT, self.bei_signal)
        os.makedirs(PROFIL, mode=0o700, exist_ok=True)
        # Behelf aus dem Machbarkeitstest: Saalburgs Standardgerät spielt jetzt auch für glibc.
        alt = os.path.join(HOME, ".asoundrc")
        try:
            with open(alt, encoding="utf-8") as f:
                if "Theatrum" in f.readline():
                    os.unlink(alt)
        except (OSError, UnicodeDecodeError):
            pass
        farben = aussehen.laden()
        einstellungen_schreiben(aussehen.skalierung(farben))
        self.dienst()
        log(f"Start, Chromium {version_chromium()}")
        widevine.aufraeumen(PROFIL)
        if not schluessel_bereit():
            self.gesperrt(farben)
            return
        if not widevine.installiert(PROFIL):
            if not self.frage(farben):
                return
            einstellungen_schreiben(aussehen.skalierung(farben))
            if not schluessel_bereit():
                self.gesperrt(farben)
                return
        else:
            threading.Thread(target=self.widevine_auffrischen, daemon=True).start()
        self.fenster = Fenster(adressen.START)
        if self.fenster.bereit.wait(60):
            self.steuerbar = True
            threading.Thread(target=self.browser_pruefen, args=(farben,), daemon=True).start()
        rc = self.fenster.b.prozess.wait()
        log(f"Ende (Rückgabe {rc})")


def main():
    global LOG
    LOG = _protokoll("theatrum.log")
    if not shutil.which(CHROMIUM):
        log("Der Browser fehlt im Paket")
        saalburg("melden", "Theatrum", "Der Browser fehlt im Paket – bitte neu installieren.")
        return 1
    t = Theatrum()
    try:
        t.laufen()
    except cdp.CdpFehler as e:
        if not t.ende:
            log(f"Der Browser ist nicht gestartet: {e}")
            saalburg("melden", "Theatrum", "Der Browser ist nicht gestartet, siehe chromium.log.")
    # Läuft schluss() noch, beendet es den Prozess, sobald der Browser zu ist.
    if t.ende:
        time.sleep(15)
    return 0


if __name__ == "__main__":
    sys.exit(main())
