"""DevTools-Protokoll über eine Pipe (kein Port): Theatrums Draht zu seinem Browser."""
import fcntl
import json
import os
import queue
import threading


class CdpFehler(Exception):
    pass


class Prozess:
    """Kindprozess in eigener Sitzung. Direkt gestartet, ohne Shell dazwischen: Die würde sonst
    schon die glibc aus dem Paket laden (LD_LIBRARY_PATH)."""

    def __init__(self, args, env, dateien):
        self.pid = os.posix_spawn(args[0], args, env, file_actions=dateien, setsid=True)
        self.rueckgabe = None
        self._ende = threading.Event()
        threading.Thread(target=self._warten, daemon=True).start()

    def _warten(self):
        self.rueckgabe = os.waitstatus_to_exitcode(os.waitpid(self.pid, 0)[1])
        self._ende.set()

    def poll(self):
        return self.rueckgabe if self._ende.is_set() else None

    def wait(self, zeit=None):
        """Rückgabe oder None, wenn der Prozess nach zeit Sekunden noch läuft."""
        return self.rueckgabe if self._ende.wait(zeit) else None


class Browser:
    """Startet Chromium mit --remote-debugging-pipe und spricht mit ihm.

    bei_ereignis(methode, parameter, sitzung) läuft in einem eigenen Thread und darf rufen().
    """

    def __init__(self, args, env, ausgabe, bei_ereignis):
        zu_r, zu_w = os.pipe()    # wir -> Chromium (dort fd 3)
        von_r, von_w = os.pipe()  # Chromium -> wir (dort fd 4)
        kind_r = fcntl.fcntl(zu_r, fcntl.F_DUPFD_CLOEXEC, 20)
        kind_w = fcntl.fcntl(von_w, fcntl.F_DUPFD_CLOEXEC, 20)
        os.close(zu_r)
        os.close(von_w)
        self.prozess = Prozess(args, env, [
            (os.POSIX_SPAWN_OPEN, 0, "/dev/null", os.O_RDONLY, 0),
            (os.POSIX_SPAWN_DUP2, ausgabe.fileno(), 1), (os.POSIX_SPAWN_DUP2, ausgabe.fileno(), 2),
            (os.POSIX_SPAWN_DUP2, kind_r, 3), (os.POSIX_SPAWN_DUP2, kind_w, 4)])
        os.close(kind_r)
        os.close(kind_w)
        self._schreiben = os.fdopen(zu_w, "wb", buffering=0)
        self._lesen = os.fdopen(von_r, "rb", buffering=0)
        self._sperre = threading.Lock()
        self._nr = 0
        self._offen = {}
        self._ereignisse = queue.Queue()
        self._bei_ereignis = bei_ereignis
        self.zu = False
        threading.Thread(target=self._leser, daemon=True).start()
        threading.Thread(target=self._verteiler, daemon=True).start()

    def _leser(self):
        rest = b""
        while True:
            try:
                d = self._lesen.read(1 << 16)
            except (OSError, ValueError):
                d = b""
            if not d:
                break
            teile = (rest + d).split(b"\0") if b"\0" in d else None
            if teile is None:
                rest += d
                continue
            rest = teile.pop()
            for t in teile:
                try:
                    n = json.loads(t)
                except ValueError:
                    continue
                if "id" in n:
                    with self._sperre:
                        q = self._offen.pop(n["id"], None)
                    if q:
                        q.put(n)
                elif "method" in n:
                    self._ereignisse.put(n)
        with self._sperre:
            self.zu = True
            offen, self._offen = self._offen, {}
        for q in offen.values():
            q.put({"error": {"message": "Browser beendet"}})
        self._ereignisse.put(None)

    def _verteiler(self):
        while (n := self._ereignisse.get()) is not None:
            self._bei_ereignis(n["method"], n.get("params", {}), n.get("sessionId"))

    def rufen(self, methode, parameter=None, sitzung=None, zeit=20):
        q = queue.Queue()
        with self._sperre:
            if self.zu:
                raise CdpFehler("Browser beendet")
            self._nr += 1
            nr = self._nr
            self._offen[nr] = q
            n = {"id": nr, "method": methode, "params": parameter or {}}
            if sitzung:
                n["sessionId"] = sitzung
            daten = memoryview(json.dumps(n).encode() + b"\0")
            try:
                while daten:
                    daten = daten[self._schreiben.write(daten):]
            except OSError as e:
                self._offen.pop(nr, None)
                raise CdpFehler(f"Browser beendet ({e})") from None
        try:
            a = q.get(timeout=zeit)
        except queue.Empty:
            with self._sperre:
                self._offen.pop(nr, None)
            raise CdpFehler(f"{methode}: keine Antwort nach {zeit} s") from None
        if "error" in a:
            raise CdpFehler(f"{methode}: {a['error'].get('message', 'Fehler')}")
        return a.get("result", {})
