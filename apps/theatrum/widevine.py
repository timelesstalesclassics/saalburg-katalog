"""Widevine-CDM von Google laden, prüfen und im Profil ablegen (Theatrum).

Nur nach ausdrücklicher Zustimmung des Nutzers (siehe theatrum.py). Quelle ist Googles
Komponenten-Update-Dienst, derselbe Weg, den Chrome nutzt:
  1. update.googleapis.com nennt Version, Adressen, Größe und SHA-256 des Pakets (CRX3).
  2. Das CRX3 wird geladen; geprüft werden Größe, SHA-256 und die RSA-Signatur (SHA-256,
     PKCS#1 v1.5) über Kopf und Archiv. Der Schlüssel muss zur Kennung der Widevine-Komponente
     passen (erste 16 Byte seines SHA-256 = oimompecagnajdejgnnjijobebaeigek) – nur Google hat
     den passenden geheimen Schlüssel.
  3. Das Archiv wird nach <profil>/WidevineCdm/<version>/ entpackt und Chromium per
     Hinweisdatei (latest-component-updated-widevine-cdm) beim nächsten Start bekannt gemacht.

Nur Python-Standardbibliothek (System-Python von Saalburg).
"""
import hashlib, io, json, os, shutil, ssl, urllib.request, uuid, zipfile

APPID = "oimompecagnajdejgnnjijobebaeigek"
UPDATE_URL = "https://update.googleapis.com/service/update2/json"
ERLAUBTE_HOSTS = ("dl.google.com", "edgedl.me.gvt1.com", "www.google.com")
MAX_GROESSE = 64 * 1024 * 1024


class Fehler(Exception):
    pass


# --- Netz -----------------------------------------------------------------------------------

def _richtlinien():
    """Proxy und zusätzliche CA aus den Administrator-Richtlinien von Chromium
    (/etc/chromium/policies/managed, root-eigen) – derselbe Weg wie der eingebaute Browser."""
    proxy, cas = None, []
    ordner = "/etc/chromium/policies/managed"
    try:
        namen = sorted(os.listdir(ordner))
    except OSError:
        return proxy, cas
    for n in namen:
        if not n.endswith(".json"):
            continue
        try:
            with open(os.path.join(ordner, n)) as f:
                r = json.load(f)
        except (OSError, ValueError):
            continue
        if isinstance(r.get("ProxyServer"), str) and r.get("ProxyMode", "fixed_servers") == "fixed_servers":
            proxy = r["ProxyServer"]
        for c in r.get("CACertificates", []) or []:
            if isinstance(c, str):
                cas.append(c)
    return proxy, cas


def _oeffner():
    ctx = ssl.create_default_context(cafile="/etc/ssl/certs/ca-certificates.crt")
    proxy, cas = _richtlinien()
    for c in cas:
        pem = c if "BEGIN CERTIFICATE" in c else (
            "-----BEGIN CERTIFICATE-----\n" + c + "\n-----END CERTIFICATE-----\n")
        ctx.load_verify_locations(cadata=pem)
    handler = [urllib.request.HTTPSHandler(context=ctx)]
    if proxy:
        p = proxy if "://" in proxy else "http://" + proxy
        handler.append(urllib.request.ProxyHandler({"https": p, "http": p}))
    else:
        handler.append(urllib.request.ProxyHandler({}))
    return urllib.request.build_opener(*handler)


def update_abfragen(chromium_version):
    anfrage = {"request": {
        "@os": "linux", "@updater": "chromium", "acceptformat": "crx3",
        "app": [{"appid": APPID, "updatecheck": {}, "version": "0.0.0.0", "enabled": True}],
        "arch": "x64", "dedup": "cr", "ismachine": False, "nacl_arch": "x86-64",
        "os": {"arch": "x86_64", "platform": "Linux", "version": "6"},
        "prodchannel": "stable", "prodversion": chromium_version, "protocol": "3.1",
        "requestid": "{%s}" % uuid.uuid4(), "sessionid": "{%s}" % uuid.uuid4(),
        "updaterversion": chromium_version}}
    req = urllib.request.Request(UPDATE_URL, data=json.dumps(anfrage).encode(),
                                 headers={"Content-Type": "application/json"})
    with _oeffner().open(req, timeout=30) as r:
        text = r.read(1 << 20).decode()
    if text.startswith(")]}'"):
        text = text.split("\n", 1)[1]
    try:
        app = json.loads(text)["response"]["app"][0]
        uc = app["updatecheck"]
        if app.get("appid") != APPID or uc.get("status") != "ok":
            raise Fehler("Google meldet keine Widevine-Version für Linux (%s)" % uc.get("status"))
        paket = uc["manifest"]["packages"]["package"][0]
        version = uc["manifest"]["version"]
        urls = [u["codebase"] + paket["name"] for u in uc["urls"]["url"]]
    except (KeyError, IndexError, ValueError, TypeError) as e:
        raise Fehler("unerwartete Antwort von update.googleapis.com (%s)" % e)
    urls = [u for u in urls if u.startswith("https://") and u.split("/")[2] in ERLAUBTE_HOSTS]
    if not urls:
        raise Fehler("keine https-Adresse von Google in der Antwort")
    if not all(c in "0123456789." for c in version):
        raise Fehler("unerwartete Versionsangabe")
    return {"version": version, "urls": urls, "sha256": paket["hash_sha256"].lower(),
            "groesse": int(paket["size"])}


def laden(info, fortschritt=None):
    if not 0 < info["groesse"] <= MAX_GROESSE:
        raise Fehler("unerwartete Größe")
    letzter = None
    for url in info["urls"]:
        try:
            with _oeffner().open(url, timeout=60) as r:
                puffer = io.BytesIO()
                while True:
                    b = r.read(1 << 16)
                    if not b:
                        break
                    puffer.write(b)
                    if puffer.tell() > info["groesse"]:
                        raise Fehler("Datei größer als angekündigt")
                    if fortschritt:
                        fortschritt(puffer.tell(), info["groesse"])
            daten = puffer.getvalue()
        except (OSError, Fehler) as e:
            letzter = e
            continue
        if len(daten) != info["groesse"]:
            letzter = Fehler("Größe stimmt nicht")
            continue
        if hashlib.sha256(daten).hexdigest() != info["sha256"]:
            letzter = Fehler("SHA-256 stimmt nicht")
            continue
        return daten
    raise Fehler("Laden fehlgeschlagen: %s" % letzter)


# --- CRX3 und RSA ---------------------------------------------------------------------------

def _varint(b, i):
    n = s = 0
    while True:
        if i >= len(b) or s > 63:
            raise Fehler("Protobuf kaputt")
        x = b[i]; i += 1
        n |= (x & 0x7F) << s; s += 7
        if not x & 0x80:
            return n, i


def _protobuf(b):
    """Felder einer Protobuf-Nachricht: Liste (nummer, wert) für Längenfelder."""
    i, felder = 0, []
    while i < len(b):
        k, i = _varint(b, i)
        nr, typ = k >> 3, k & 7
        if typ == 2:
            n, i = _varint(b, i)
            if i + n > len(b):
                raise Fehler("Protobuf kaputt")
            felder.append((nr, b[i:i + n])); i += n
        elif typ == 0:
            _, i = _varint(b, i)
        elif typ == 5:
            i += 4
        elif typ == 1:
            i += 8
        else:
            raise Fehler("Protobuf: Typ %d" % typ)
    return felder


def _der(b, i):
    tag = b[i]; n = b[i + 1]; i += 2
    if n & 0x80:
        k = n & 0x7F
        n = int.from_bytes(b[i:i + k], "big"); i += k
    return tag, b[i:i + n], i + n


def _rsa_schluessel(spki):
    """SubjectPublicKeyInfo (DER) -> (n, e); nur rsaEncryption."""
    tag, seq, _ = _der(spki, 0)
    if tag != 0x30:
        raise Fehler("Schlüssel kein DER")
    tag, alg, i = _der(seq, 0)
    if b"\x2a\x86\x48\x86\xf7\x0d\x01\x01\x01" not in alg:
        raise Fehler("kein RSA-Schlüssel")
    tag, bits, _ = _der(seq, i)
    if tag != 0x03 or bits[0] != 0:
        raise Fehler("Schlüssel kaputt")
    tag, rsa, _ = _der(bits[1:], 0)
    tag, n, j = _der(rsa, 0)
    tag, e, _ = _der(rsa, j)
    return int.from_bytes(n, "big"), int.from_bytes(e, "big")


_DIGESTINFO_SHA256 = bytes.fromhex("3031300d060960864801650304020105000420")


def _rsa_pruefen(spki, signatur, nachricht):
    n, e = _rsa_schluessel(spki)
    k = (n.bit_length() + 7) // 8
    if len(signatur) != k or n.bit_length() < 1024:
        return False
    m = pow(int.from_bytes(signatur, "big"), e, n).to_bytes(k, "big")
    erwartet = _DIGESTINFO_SHA256 + hashlib.sha256(nachricht).digest()
    return m == b"\x00\x01" + b"\xff" * (k - 3 - len(erwartet)) + b"\x00" + erwartet


# SHA-256 des Google-Herausgeberschlüssels für CRX3 (wie kPublisherKeyHash in Chromium,
# components/crx_file/crx_verifier.cc)
PUBLISHER_KEY_HASH = bytes.fromhex("61f7f2a6bfcf74cd0bc1fe2497cc9b04254c658f79f2145392867ea8366367cf")

# NIST P-256
_P = 0xffffffff00000001000000000000000000000000ffffffffffffffffffffffff
_A = _P - 3
_N = 0xffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc632551
_G = (0x6b17d1f2e12c4247f8bce6e563a440f277037d812deb33a0f4a13945d898c296,
      0x4fe342e2fe1a7f9b8ee7eb4a7c0f9e162bce33576b315ececbb6406837bf51f5)


def _addieren(p, q):
    if p is None:
        return q
    if q is None:
        return p
    if p[0] == q[0] and (p[1] + q[1]) % _P == 0:
        return None
    if p == q:
        l = (3 * p[0] * p[0] + _A) * pow(2 * p[1], -1, _P) % _P
    else:
        l = (q[1] - p[1]) * pow(q[0] - p[0], -1, _P) % _P
    x = (l * l - p[0] - q[0]) % _P
    return x, (l * (p[0] - x) - p[1]) % _P


def _mal(k, p):
    r = None
    while k:
        if k & 1:
            r = _addieren(r, p)
        p = _addieren(p, p)
        k >>= 1
    return r


def _ecdsa_pruefen(spki, signatur, nachricht):
    tag, seq, _ = _der(spki, 0)
    tag, alg, i = _der(seq, 0)
    if (b"\x2a\x86\x48\xce\x3d\x02\x01" not in alg            # ecPublicKey
            or b"\x2a\x86\x48\xce\x3d\x03\x01\x07" not in alg):  # prime256v1
        return False
    tag, bits, _ = _der(seq, i)
    pkt = bits[1:]
    if bits[0] != 0 or len(pkt) != 65 or pkt[0] != 4:
        return False
    q = (int.from_bytes(pkt[1:33], "big"), int.from_bytes(pkt[33:], "big"))
    if (q[1] * q[1] - q[0] ** 3 - _A * q[0]) % _P != 0x5ac635d8aa3a93e7b3ebbd55769886bc651d06b0cc53b0f63bce3c3e27d2604b:
        return False
    tag, rs, _ = _der(signatur, 0)
    tag, r, j = _der(rs, 0)
    tag, s, _ = _der(rs, j)
    r, s = int.from_bytes(r, "big"), int.from_bytes(s, "big")
    if not (0 < r < _N and 0 < s < _N):
        return False
    z = int.from_bytes(hashlib.sha256(nachricht).digest(), "big")
    w = pow(s, -1, _N)
    pt = _addieren(_mal(z * w % _N, _G), _mal(r * w % _N, q))
    return pt is not None and pt[0] % _N == r


def _crx_id(spki):
    return "".join(chr(ord("a") + int(c, 16)) for c in hashlib.sha256(spki).hexdigest()[:32])


def crx3_pruefen(daten):
    """Prüft das CRX3 und gibt das ZIP-Archiv zurück."""
    if daten[:4] != b"Cr24" or int.from_bytes(daten[4:8], "little") != 3:
        raise Fehler("kein CRX3")
    kopf_n = int.from_bytes(daten[8:12], "little")
    kopf = daten[12:12 + kopf_n]
    archiv = daten[12 + kopf_n:]
    if len(kopf) != kopf_n or not archiv:
        raise Fehler("CRX3 abgeschnitten")
    try:
        felder = _protobuf(kopf)
    except IndexError:
        raise Fehler("CRX3-Kopf kaputt")
    signiert = [w for nr, w in felder if nr == 10000]
    if len(signiert) != 1:
        raise Fehler("CRX3 ohne signierte Kopfdaten")
    crx_id = [w for nr, w in _protobuf(signiert[0]) if nr == 1]
    if len(crx_id) != 1 or "".join(chr(ord("a") + (x >> 4)) + chr(ord("a") + (x & 15)) for x in crx_id[0]) != APPID:
        raise Fehler("CRX3 gehört nicht zur Widevine-Komponente")
    nachricht = (b"CRX3 SignedData\x00" + len(signiert[0]).to_bytes(4, "little")
                 + signiert[0] + archiv)
    # Wie Chromium (CRX3_WITH_PUBLISHER_PROOF): jede Signatur muss stimmen, eine davon vom
    # Schlüssel der Komponente, eine vom Google-Herausgeberschlüssel.
    komponente = herausgeber = False
    for nr, beweis in felder:
        if nr not in (2, 3):  # 2 = sha256_with_rsa, 3 = sha256_with_ecdsa
            continue
        teile = dict(_protobuf(beweis))
        spki, sig = teile.get(1), teile.get(2)
        if not spki or not sig:
            raise Fehler("CRX3-Beweis unvollständig")
        try:
            ok = (_rsa_pruefen if nr == 2 else _ecdsa_pruefen)(spki, sig, nachricht)
        except (IndexError, ValueError, Fehler):
            ok = False
        if not ok:
            raise Fehler("eine Signatur im CRX3 ist ungültig")
        if _crx_id(spki) == APPID:
            komponente = True
        if hashlib.sha256(spki).digest() == PUBLISHER_KEY_HASH:
            herausgeber = True
    if not komponente:
        raise Fehler("keine gültige Signatur mit dem Schlüssel der Widevine-Komponente")
    if not herausgeber:
        raise Fehler("keine gültige Signatur von Google (Herausgeberschlüssel)")
    return archiv


# --- Ablegen --------------------------------------------------------------------------------

def ablegen(archiv, profil, version):
    basis = os.path.join(profil, "WidevineCdm")
    ziel = os.path.join(basis, version)
    neu = ziel + ".neu"
    shutil.rmtree(neu, ignore_errors=True)
    os.makedirs(neu)
    with zipfile.ZipFile(io.BytesIO(archiv)) as z:
        for e in z.infolist():
            name = e.filename
            teile = name.split("/")
            if name.startswith("/") or ".." in teile or "\\" in name:
                raise Fehler("unerlaubter Name im Archiv: %r" % name)
            if e.is_dir():
                continue
            if e.file_size > MAX_GROESSE:
                raise Fehler("Eintrag zu groß")
            p = os.path.join(neu, *teile)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with z.open(e) as q, open(p, "wb") as f:
                shutil.copyfileobj(q, f)
    so = os.path.join(neu, "_platform_specific", "linux_x64", "libwidevinecdm.so")
    if not os.path.isfile(so) or not os.path.isfile(os.path.join(neu, "manifest.json")):
        raise Fehler("Archiv ohne libwidevinecdm.so oder manifest.json")
    with open(os.path.join(neu, "manifest.json")) as f:
        m = json.load(f)
    if m.get("version") != version:
        raise Fehler("Version im Archiv passt nicht")
    shutil.rmtree(ziel, ignore_errors=True)
    os.rename(neu, ziel)
    hinweis = os.path.join(basis, "latest-component-updated-widevine-cdm")
    with open(hinweis + ".neu", "w") as f:
        json.dump({"Path": ziel}, f)
    os.rename(hinweis + ".neu", hinweis)
    return ziel


def aufraeumen(profil):
    """Alte CDM-Versionen löschen. Nur vor dem Start des Browsers: Ein laufender Browser lädt
    die CDM erst bei Bedarf aus ihrem Ordner."""
    da = installiert(profil)
    if not da:
        return
    basis = os.path.join(profil, "WidevineCdm")
    for n in os.listdir(basis):
        p = os.path.join(basis, n)
        if os.path.isdir(p) and n != da[0]:
            shutil.rmtree(p, ignore_errors=True)


def installiert(profil):
    """(version, ordner) der abgelegten CDM oder None."""
    hinweis = os.path.join(profil, "WidevineCdm", "latest-component-updated-widevine-cdm")
    try:
        with open(hinweis) as f:
            pfad = json.load(f)["Path"]
        with open(os.path.join(pfad, "manifest.json")) as f:
            v = json.load(f)["version"]
        if os.path.isfile(os.path.join(pfad, "_platform_specific", "linux_x64", "libwidevinecdm.so")):
            return v, pfad
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None
