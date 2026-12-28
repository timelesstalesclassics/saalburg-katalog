"""Steuerung durch Claude: die Befehle, die Theatrum für seinen MCP-Server ausführt.

Schranken (gelten hier in der App, nicht nur als Bitte an Claude):
- Auf Anmeldeseiten geht nichts außer „stand“.
- In Passwort-, Code- und PIN-Felder wird nie getippt.
- Kaufen, Leihen, Abos, Bezahlen, Kündigen nur mit bestaetigt = true; das darf Claude nur
  setzen, wenn der Nutzer genau das im Chat ausdrücklich bestätigt hat.
- Geöffnet wird nur, was auch das Fenster zeigt (adressen.py).
"""
import json
import re

import adressen


class Abgelehnt(Exception):
    pass


HEIKEL = re.compile(
    r"kauf|leih|abonn|\babo\b|mitglied(schaft)?\b|probe(zeit|monat|abo)|\btesten\b|bestell"
    r"|bezahl|zahlung|kündig|gutschein|in den warenkorb|€|\beur\b"
    r"|\bbuy\b|\brent\b|purchase|subscri|\btrial\b|\border\b|checkout|\bpay\b|cancel", re.I)

TASTEN = {
    "Enter": ("Enter", 13, "\r"), "Escape": ("Escape", 27, None), "Tab": ("Tab", 9, None),
    "Leertaste": ("Space", 32, " "), "Links": ("ArrowLeft", 37, None),
    "Rechts": ("ArrowRight", 39, None), "Hoch": ("ArrowUp", 38, None),
    "Runter": ("ArrowDown", 40, None), "f": ("KeyF", 70, "f"),
}

_LESEN = """(() => {
  const sichtbar = e => { const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width > 2 && r.height > 2 && s.visibility !== 'hidden' && s.display !== 'none'; };
  const name = e => (e.getAttribute('aria-label') || e.innerText || e.placeholder || e.title
    || (e.querySelector('img[alt]') || {}).alt || '').replace(/\\s+/g, ' ').trim().slice(0, 90);
  const alle = [...document.querySelectorAll(
    'a[href],button,input:not([type=hidden]),select,textarea,[role=button],[role=link],[role=menuitem],[role=radio],[role=tab]')]
    .filter(sichtbar);
  window.__theatrum = [];
  const liste = [];
  for (const e of alle) {
    const n = name(e); if (!n) continue;
    window.__theatrum.push(e);
    const r = e.getBoundingClientRect();
    liste.push({nr: window.__theatrum.length, art: e.tagName.toLowerCase(), name: n,
      im_bild: r.bottom > 0 && r.top < innerHeight && r.right > 0 && r.left < innerWidth});
    if (liste.length >= 150) break;
  }
  return {adresse: location.href, titel: document.title,
    text: (document.body ? document.body.innerText : '').replace(/\\n{3,}/g, '\\n\\n').slice(0, 6000),
    elemente: liste};
})()"""

# Beschreibt ein Element so, dass Python entscheiden kann, ob es heikel oder geschützt ist.
_WAS = """(e => { if (!e) return null;
  const k = e.closest('a,button,[role=button],[role=link],input,label') || e;
  const form = e.closest('form');
  const knopf = form ? form.querySelector('[type=submit],button:not([type=button])') : null;
  const t = x => x ? [x.innerText, x.value && x.type !== 'password' && /^(submit|button)$/.test(x.type || '') ? x.value : '',
    x.getAttribute('aria-label'), x.title].filter(Boolean).join(' ') : '';
  const f = e.matches('input,textarea,[contenteditable=true]') ? e : null;
  return {name: t(k).replace(/\\s+/g, ' ').slice(0, 300), ziel: k.href || '',
    absenden: t(knopf).replace(/\\s+/g, ' ').slice(0, 300), feld: !!f,
    feldinfo: f ? [f.type, f.autocomplete, f.name, f.id, f.placeholder, f.getAttribute('aria-label'),
      f.inputMode].filter(Boolean).join(' ') : ''};
})(%s)"""

GESCHUETZT = re.compile(
    r"password|passwor|kennwort|one-time|\botp\b|totp|\btan\b|\bpin\b|2fa|mfa|passcode|cc-|"
    r"card|karte|iban|cvv|cvc|code|numeric|\bemail\b|e-mail|\btel\b", re.I)


class Steuerung:
    """fenster liefert: adresse(), js(ausdruck), cdp(methode, parameter), oeffnen(url), infos()."""

    def __init__(self, fenster):
        self.f = fenster

    def ausfuehren(self, befehl, a):
        if befehl not in self.BEFEHLE:
            raise Abgelehnt(f"unbekannter Befehl {befehl}")
        if befehl != "stand" and adressen.ist_anmeldung(self.f.adresse()):
            raise Abgelehnt("Gerade ist eine Anmeldeseite offen. Dort liest, fotografiert und "
                            "tippt Claude nichts – der Nutzer meldet sich selbst an.")
        return self.BEFEHLE[befehl](self, a)

    # --- Schranken ---
    def _heikel(self, was, a, mit_absenden=False):
        ziel = was["ziel"]
        text = was["name"] + (" " + was["absenden"] if mit_absenden else "")
        pfad = re.sub(r"[?#].*", "", ziel)
        treffer = HEIKEL.search(text) or re.search(r"/(checkout|buy|purchase|signup|offers?)\b", pfad, re.I)
        if treffer and a.get("bestaetigt") is not True:
            raise Abgelehnt(
                f"„{text.strip()[:100]}“ kann Geld kosten oder ein Abo ändern. Nur nachdem der Nutzer "
                "genau das im Chat ausdrücklich bestätigt hat, noch einmal mit bestaetigt = true.")

    def _element(self, nr):
        if not isinstance(nr, int) or isinstance(nr, bool) or nr < 1:
            raise Abgelehnt("nummer fehlt (aus seite_lesen)")
        ausdruck = f"(window.__theatrum || [])[{nr - 1}]"
        if not self.f.js(f"(e => !!e && e.isConnected)({ausdruck})"):
            raise Abgelehnt("Dieses Element gibt es nicht mehr – bitte seite_lesen wiederholen.")
        return ausdruck

    # --- Befehle ---
    def stand(self, a):
        i = self.f.infos()
        if adressen.ist_anmeldung(self.f.adresse()):
            return {**i, "seite": "Anmeldung (nur der Nutzer)"}
        w = self.f.js("(v => v ? {laeuft: !v.paused, sekunde: Math.round(v.currentTime), "
                      "dauer: isFinite(v.duration) ? Math.round(v.duration) : null, "
                      "aufloesung: v.videoWidth + 'x' + v.videoHeight, stumm: v.muted, "
                      "lautstaerke: Math.round(v.volume * 100)} : null)" + _VIDEO)
        return {**i, "seite": self.f.js("document.title"), "adresse": self.f.adresse(), "wiedergabe": w}

    def seite_lesen(self, a):
        return self.f.js(_LESEN)

    def bildschirmfoto(self, a):
        r = self.f.cdp("Page.captureScreenshot", {"format": "jpeg", "quality": 70})
        return {"bild": r["data"], "typ": "image/jpeg"}

    def oeffnen(self, a):
        url = str(a.get("adresse", ""))
        if adressen.einordnen(url) != adressen.ZEIGEN:
            raise Abgelehnt("Theatrum öffnet nur Prime Video auf amazon.de.")
        if re.search(r"/(checkout|buy|purchase|signup|offers?)\b", re.sub(r"[?#].*", "", url), re.I):
            self._heikel({"name": url, "ziel": url, "absenden": ""}, a)
        self.f.oeffnen(url)
        return {"ok": "geöffnet, mit seite_lesen nachsehen"}

    def suchen(self, a):
        b = str(a.get("begriff", "")).strip()
        if not b or len(b) > 200:
            raise Abgelehnt("begriff fehlt oder ist zu lang")
        self.f.oeffnen(adressen.suche(b))
        return {"ok": f"Suche nach „{b}“ geöffnet, mit seite_lesen nachsehen"}

    def klicken(self, a):
        e = self._element(a.get("nummer"))
        was = self.f.js(_WAS % e)
        self._heikel(was, a)
        p = self.f.js("(e => { e.scrollIntoView({block: 'center', inline: 'center', behavior: 'instant'});"
                      " const r = e.getBoundingClientRect(); const x = r.x + r.width / 2, y = r.y + r.height / 2;"
                      " const o = document.elementFromPoint(x, y);"
                      " return {x, y, frei: !!o && (e.contains(o) || o.contains(e))}; })(" + e + ")")
        if not p["frei"]:
            raise Abgelehnt("Das Element ist verdeckt (z. B. von einem Dialog) – seite_lesen wiederholen.")
        # CDP rechnet in Fensterpunkten, die Seite in ihren (Seitenzoom ist schon enthalten)
        for typ in ("mouseMoved", "mousePressed", "mouseReleased"):
            self.f.cdp("Input.dispatchMouseEvent", {"type": typ, "x": p["x"], "y": p["y"],
                       "button": "none" if typ == "mouseMoved" else "left",
                       "clickCount": 0 if typ == "mouseMoved" else 1})
        return {"ok": f"geklickt: {was['name'][:80]}"}

    def eingeben(self, a):
        e = self._element(a.get("nummer"))
        text = str(a.get("text", ""))
        was = self.f.js(_WAS % e)
        if not was["feld"]:
            raise Abgelehnt("Das ist kein Textfeld.")
        if GESCHUETZT.search(was["feldinfo"]) or re.fullmatch(r"\s*\d{4,8}\s*", text):
            raise Abgelehnt("In Anmelde-, Code-, PIN- und Zahlungsfelder tippt nur der Nutzer.")
        if len(text) > 500 or any(ord(c) < 32 for c in text):
            raise Abgelehnt("Text zu lang oder mit Steuerzeichen")
        self.f.js("(e => { e.focus(); if (e.select) e.select(); })(" + e + ")")
        self.f.cdp("Input.insertText", {"text": text})
        return {"ok": "eingegeben (zum Absenden: taste Enter)"}

    def taste(self, a):
        name = a.get("taste")
        if name not in TASTEN:
            raise Abgelehnt("taste: eine von " + ", ".join(TASTEN))
        if name in ("Enter", "Leertaste"):
            was = self.f.js(_WAS % "document.activeElement")
            if was and not (was["feld"] and name == "Leertaste"):
                self._heikel(was if was["name"] and len(was["name"]) < 300 else {**was, "name": ""},
                             a, mit_absenden=was["feld"])
        code, vk, text = TASTEN[name]
        key = {"Space": " ", "KeyF": "f"}.get(code, code)
        n = {"code": code, "key": key, "windowsVirtualKeyCode": vk}
        self.f.cdp("Input.dispatchKeyEvent", {"type": "keyDown" if text else "rawKeyDown", **n,
                                              **({"text": text} if text else {})})
        self.f.cdp("Input.dispatchKeyEvent", {"type": "keyUp", **n})
        return {"ok": f"{name} gedrückt"}

    def scrollen(self, a):
        s = a.get("seiten", 1)
        if not isinstance(s, (int, float)) or not -20 <= s <= 20:
            raise Abgelehnt("seiten: Zahl von -20 bis 20")
        return {"ok": self.f.js(f"(scrollBy({{top: innerHeight * 0.85 * {float(s)}, behavior: 'instant'}}), "
                                "'Position ' + Math.round(scrollY) + ' von ' + document.documentElement.scrollHeight)")}

    def zurueck(self, a):
        h = self.f.cdp("Page.getNavigationHistory", {})
        i = h["currentIndex"] - 1
        while i >= 0 and (adressen.einordnen(h["entries"][i]["url"]) != adressen.ZEIGEN
                          or adressen.ist_anmeldung(h["entries"][i]["url"])):
            i -= 1
        if i < 0:
            raise Abgelehnt("Es gibt keine vorige Seite.")
        self.f.cdp("Page.navigateToHistoryEntry", {"entryId": h["entries"][i]["id"]})
        return {"ok": "zurück"}

    def wiedergabe(self, a):
        akt = a.get("aktion")
        wert = a.get("wert")
        if akt in ("springen", "lautstaerke") and (not isinstance(wert, (int, float)) or isinstance(wert, bool)):
            raise Abgelehnt("wert fehlt (Sekunden bzw. Prozent)")
        tun = {
            "abspielen": "v.play().catch(() => {})", "pause": "v.pause()",
            "springen": f"v.currentTime = Math.max(0, v.currentTime + ({json.dumps(wert)}))",
            "lautstaerke": f"v.volume = Math.min(1, Math.max(0, ({json.dumps(wert)}) / 100))",
        }.get(akt)
        if tun is None:
            raise Abgelehnt("aktion: abspielen, pause, springen oder lautstaerke")
        if not self.f.js("(v => { if (!v) return false; " + tun + "; return true; })" + _VIDEO):
            raise Abgelehnt("Gerade ist kein Video offen.")
        return {"ok": akt}

    BEFEHLE = {n: f for n, f in list(locals().items())
               if callable(f) and not n.startswith("_") and n != "ausfuehren"}


# Das größte Video der Seite, das etwas zeigt
_VIDEO = ("([...document.querySelectorAll('video')].filter(v => v.readyState > 0)"
          ".sort((a, b) => b.clientWidth * b.clientHeight - a.clientWidth * a.clientHeight)[0])")
