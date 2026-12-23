"""Welche Adressen Theatrum im eigenen Fenster zeigt.

Nur Prime Video auf amazon.de und die Seiten, die Amazon für die Anmeldung braucht. Alles
andere gehört in den Browser von Saalburg.
"""
import re
from urllib.parse import quote, urlsplit

START = "https://www.amazon.de/gp/video/storefront"
SUCHE = "https://www.amazon.de/gp/video/search?phrase="
HOSTS = ("www.amazon.de", "amazon.de")

ZEIGEN = "zeigen"        # im Fenster öffnen
STARTSEITE = "start"     # stattdessen die Startseite von Prime Video öffnen
DRAUSSEN = "draussen"    # nicht öffnen, Adresse an Saalburgs Leiste geben

_VIDEO = ("/gp/video", "/video", "/amazon-video")
# Anmelden, Abmelden, Bestätigungscode, Passkey, Captcha
_ANMELDUNG = ("/ap", "/ax", "/a", "/gp/sign-in.html", "/gp/flex/sign-out.html")
_SONST = ("/errors/validatecaptcha", "/gp/navigation/redirector.html")
# Dorthin schickt Amazon nach dem Abmelden
_STARTSEITEN = ("", "/gp/homepage.html", "/ref=nav_logo")


def _pfad(url):
    """Kleingeschriebener Pfad ohne Sprachvorsatz (/-/en/…) oder None, wenn fremd."""
    try:
        t = urlsplit(url)
        port = t.port
    except ValueError:
        return None
    if (t.scheme != "https" or (t.hostname or "") not in HOSTS or port not in (None, 443)
            or t.username is not None or t.password is not None):
        return None
    p = t.path
    if "\\" in p or "%" in p and re.search(r"%(2e|2f|5c)", p, re.I) or ".." in p.split("/"):
        return None
    p = re.sub(r"^/-/[a-z]{2}(?=/|$)", "", p.lower())
    return p.rstrip("/")


def _unter(p, liste):
    return any(p == a or p.startswith(a + "/") for a in liste)


def ist_anmeldung(url):
    p = _pfad(url)
    return p is not None and _unter(p, _ANMELDUNG)


def einordnen(url):
    p = _pfad(url)
    if p is None:
        return DRAUSSEN
    if _unter(p, _VIDEO) or _unter(p, _ANMELDUNG) or _unter(p, _SONST):
        return ZEIGEN
    if p in _STARTSEITEN:
        return STARTSEITE
    return DRAUSSEN


def suche(begriff):
    return SUCHE + quote(begriff, safe="")
