#!/usr/bin/env python3
"""Filamentor-Server – Filamentdatenbank für NAS/Docker.

Nur Python-Standardbibliothek (sqlite3 + http.server), keine Abhängigkeiten.
Die ESP32-Waage meldet sich regelmäßig per POST /api/device/report und
bekommt dabei Befehle (Tara, Kalibrieren, Tag beschreiben) zurück.

Umgebungsvariablen:
  PORT          Port der Weboberfläche (Standard 8077)
  DATA_DIR      Ordner für die Datenbank (Standard /data)
  DEVICE_TOKEN  Geheimer Schlüssel, den die Waage mitschickt (empfohlen)
  APP_PASSWORD  Optionales Passwort für die Weboberfläche (HTTP Basic Auth)
  UPDATE_REPO   Optional: GitHub-Repository für App-Updates, z. B. "deinname/filamentor"
"""
import base64
import csv
import io
import tempfile
import hmac
import imaplib
import socket
import ssl
import json
import math
import os
import re
import secrets
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
VERSION = "1.12.1"
import maintenance  # noqa: E402
from maintenance import MaintError  # noqa: E402

maintenance.bootstrap(__file__, VERSION)   # startet ein installiertes, neueres Update
from importers import ImportFormatError, detect_and_convert  # noqa: E402
import printers  # noqa: E402
import ofd  # noqa: E402
import labelprint  # noqa: E402
import mailorders  # noqa: E402
from colors import color_label  # noqa: E402
from events import EventLog  # noqa: E402
from readers import Readers  # noqa: E402
from types import SimpleNamespace  # noqa: E402

PORT = int(os.environ.get("PORT", "8077"))
DATA_DIR = os.environ.get("DATA_DIR", "/data")
DEVICE_TOKEN = os.environ.get("DEVICE_TOKEN", "")
APP_PASSWORD = os.environ.get("APP_PASSWORD", "")
HERE = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(HERE, "web", "index.html")
WEB_ASSETS = {"/manifest.webmanifest": ("manifest.webmanifest", "application/manifest+json"),
              "/icon-180.png": ("icon-180.png", "image/png"), "/icon-192.png": ("icon-192.png", "image/png"),
              "/icon-512.png": ("icon-512.png", "image/png"), "/favicon.ico": ("icon-192.png", "image/png"),
              "/apple-touch-icon.png": ("icon-180.png", "image/png"), "/apple-touch-icon-precomposed.png": ("icon-180.png", "image/png"),
              "/sw.js": ("sw.js", "text/javascript; charset=utf-8"), "/offline.html": ("offline.html", "text/html; charset=utf-8")}

MAX_LOG = 50            # Verlaufseinträge pro Spule
STABLE_HOLD_S = 1.5     # so lange stabil, bevor automatisch gebucht wird
MIN_WEIGHT_G = 30       # darunter gilt die Waage als leer
OFFLINE_AFTER_S = 5     # Waage gilt als offline, wenn sie sich so lange nicht meldet
MAX_BODY = 4 * 1024 * 1024
MAX_IMPORT = 512 * 1024 * 1024   # FilaMan-Exporte können Fotos enthalten
ID_RE = re.compile(r"^[A-Za-z0-9_\-.~:@+]{1,60}$")
HEX_RE = re.compile(r"^#[0-9a-fA-F]{6}$")

os.makedirs(DATA_DIR, exist_ok=True)
lock = threading.RLock()
_db_path = os.path.join(DATA_DIR, "filamentor.db")
_old_db = os.path.join(DATA_DIR, "spulenlager.db")   # Name vor der Umbenennung
if not os.path.exists(_db_path) and os.path.exists(_old_db):
    for ext in ("", "-wal", "-shm"):
        if os.path.exists(_old_db + ext):
            os.rename(_old_db + ext, _db_path + ext)
con = sqlite3.connect(_db_path, check_same_thread=False)
con.execute("PRAGMA journal_mode=WAL")
con.execute("CREATE TABLE IF NOT EXISTS spools (id TEXT PRIMARY KEY, data TEXT NOT NULL)")
con.execute("CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT NOT NULL)")
con.commit()
evlog = None   # Protokoll, wird unten nach den Hilfsfunktionen geöffnet

rev = int(time.time())  # steigt bei jeder Datenänderung; UI lädt dann neu
devices = {}            # Name -> Zustand der Waage


def now_ms():
    return time.time() * 1000


def num(v, d=0.0):
    try:
        f = float(str(v).replace(",", "."))
        return f if f == f and abs(f) != float("inf") else d
    except (TypeError, ValueError):
        return d


# ---------- Datenbank ----------
def all_spools():
    with lock:
        return [json.loads(r[0]) for r in con.execute("SELECT data FROM spools")]


def get_spool(sid):
    with lock:
        r = con.execute("SELECT data FROM spools WHERE id=?", (sid,)).fetchone()
        return json.loads(r[0]) if r else None


MANUAL_NOTE = {"wiegen": "Von Hand gewogen", "verbrauch": "Verbrauch von Hand gebucht"}


def printer_name(pid):
    for p in setting("printers", []) or []:
        if isinstance(p, dict) and p.get("id") == pid:
            return p.get("name") or "Drucker"
    return "Drucker"


def record_event(old, s, ev=None):
    """Schreibt eine Bestandsänderung ins Protokoll. ev: {k, src, ref, job, note} überschreibt die Erkennung."""
    if evlog is None:
        return
    ev = ev or {}
    new_rem = round(num(s.get("remaining")))
    if old is None:
        d, k = new_rem, ev.get("k") or "neu"
    else:
        d = new_rem - round(num(old.get("remaining")))
        if not d:
            return
        last_t = max([num(e.get("t")) for e in old.get("log") or [] if isinstance(e, dict)] or [0])
        fresh = [e for e in s.get("log") or [] if isinstance(e, dict) and num(e.get("t")) > last_t]
        k = ev.get("k") or (fresh[-1].get("k") if fresh else "") or ("nachgefuellt" if d > 0 else "korrektur")
        if k == "korrektur" and d > 0:
            k = "nachgefuellt"
    src = ev.get("src") or {"waage": "Waage", "druck": "Drucker", "neu": "App", "import": "Import"}.get(k, "App (manuell)")
    note = ev.get("note") or MANUAL_NOTE.get(k, "")
    if not note and old is not None and k in ("korrektur", "nachgefuellt"):
        note = f"Rest von {round(num(old.get('remaining')))} g auf {new_rem} g geändert"
    try:
        evlog.add(now_ms(), s.get("id"), f"{s.get('brand') or ''} {s.get('material') or ''} {color_label(s)}".strip(), s.get("hex"),
                  d, new_rem, k, src, ev.get("job", ""), ev.get("ref", ""), note)
    except sqlite3.Error as e:   # das Protokoll darf das Buchen nie verhindern
        print(f"Protokoll: {e}", flush=True)


def mark_restock(old, s):
    """Nachkaufliste: Eine Spule, die gerade leer geworden ist, kommt automatisch auf die Liste.
    Wird sie wieder befüllt, fliegt sie von selbst herunter. restock = Zeitpunkt (ms) oder 0."""
    rem = round(num(s.get("remaining")))
    if "restock" not in s and old:
        s["restock"] = num(old.get("restock"))
    s["restock"] = num(s.get("restock"))
    if rem > 0:
        s["restock"] = 0
    elif old is not None and round(num(old.get("remaining"))) > 0 and not s["restock"]:
        s["restock"] = now_ms()
    if not s["restock"]:
        s.pop("restock", None)


ORDERED = "Bestellt"


def on_list(s):
    """Steht die Spule auf der Nachkaufliste? (fast leer ≤ 15 % oder leer geworden, noch nicht nachbestellt)"""
    if s.get("reordered") or s.get("location") == ORDERED:
        return False
    rem, net = num(s.get("remaining")), num(s.get("net"), 1000) or 1000
    return rem / net <= 0.15 if round(rem) > 0 else bool(num(s.get("restock")))


def _hex_rgb(h):
    h = str(h or "#888888").lstrip("#")
    try:
        return [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    except ValueError:
        return [136, 136, 136]


def reorder_match(new):
    """Sucht zur neu bestellten Spule die passende Spule auf der Nachkaufliste (Marke, Material, Farbe)."""
    def key(v):
        return re.sub(r"[^A-Z0-9]", "", str(v or "").upper())
    best, bd = None, 1e9
    for c in all_spools():
        if c.get("id") == new.get("id") or not on_list(c):
            continue
        if key(c.get("brand")) != key(new.get("brand")) or key(c.get("material")) != key(new.get("material")):
            continue
        same_name = key(color_label(c)) and key(color_label(c)) == key(color_label(new))
        d = math.dist(_hex_rgb(c.get("hex")), _hex_rgb(new.get("hex")))
        if not same_name and d > 60:
            continue
        score = (0 if same_name else d) + num(c.get("remaining")) / 100
        if score < bd:
            best, bd = c, score
    return best


def link_reorder(new, old=None):
    """Verknüpft eine Nachbestellung mit der Spule auf der Liste: die alte fliegt von der Liste."""
    old = old or reorder_match(new)
    if not old:
        return None
    new["replaces"] = old["id"]
    new["prevLoc"] = "" if old.get("location") in (ORDERED, "Storniert") else str(old.get("location") or "")
    old["reordered"] = new["id"]
    put_spool(old)
    return old


def arrived(s):
    """Nachbestellung ist angekommen: ins normale Lager (an den Ort der alten Spule)."""
    s["location"] = s.pop("prevLoc", "") or ""
    s.pop("ordered", None)
    s["arrived"] = now_ms()
    put_spool(s)
    return s


def cancel_order(s):
    s["location"] = "Storniert"
    s.pop("ordered", None)
    old = get_spool(str(s.get("replaces") or ""))
    if old and old.get("reordered") == s.get("id"):
        old.pop("reordered", None)
        put_spool(old)
    put_spool(s)


def put_spool(s, bump=True, ev=None):
    global rev
    with lock:
        old = get_spool(s["id"])
        mark_restock(old, s)
        record_event(old, s, ev)
        con.execute("INSERT OR REPLACE INTO spools (id, data) VALUES (?, ?)", (s["id"], json.dumps(s, ensure_ascii=False)))
        con.commit()
        if bump:
            rev += 1


def delete_spool(sid):
    global rev
    with lock:
        old = get_spool(sid)
        if old and round(num(old.get("remaining"))) > 0:
            gone = dict(old, remaining=0)
            record_event(old, gone, {"k": "geloescht", "src": "App", "note": "Spule gelöscht"})
        n = con.execute("DELETE FROM spools WHERE id=?", (sid,)).rowcount
        con.commit()
        rev += 1
        return n > 0


def setting(k, default):
    with lock:
        r = con.execute("SELECT v FROM kv WHERE k=?", (k,)).fetchone()
        return json.loads(r[0]) if r else default


def set_setting(k, v):
    with lock:
        con.execute("INSERT OR REPLACE INTO kv (k, v) VALUES (?, ?)", (k, json.dumps(v)))
        con.commit()


evlog = EventLog(os.path.join(DATA_DIR, "protokoll.db"), num(os.environ.get("EVENTS_MAX_GB"), 100) * 1024 ** 3)
readers = Readers(os.path.join(DATA_DIR, "wandleser.json"))


def spool_label(s):
    return f"{s.get('brand') or ''} {s.get('material') or ''} {color_label(s)}".strip() or "Spule"


def sanitize(o):
    """Bringt eine Spule aus UI oder Import in eine saubere Form."""
    if not isinstance(o, dict):
        raise ValueError("Objekt erwartet")
    s = {k: v for k, v in o.items() if isinstance(k, str) and len(k) < 40}
    sid = str(s.get("id") or "")
    s["id"] = sid if ID_RE.match(sid) else secrets.token_hex(6)
    for k in ("brand", "material", "colorName", "location", "temp", "bedTemp", "bought", "nfc", "notes"):
        s[k] = str(s.get(k) or "")[:2000]
    s["nfc"] = s["nfc"].strip().upper()
    s["material"] = s["material"] or "PLA"
    s["diameter"] = str(s.get("diameter") or "1.75")
    s["hex"] = s.get("hex") if HEX_RE.match(str(s.get("hex") or "")) else "#888888"
    s["net"] = num(s.get("net"), 1000) or 1000
    s["tare"] = max(0, num(s.get("tare"), 0))
    s["remaining"] = max(0, round(num(s.get("remaining"), s["net"])))
    s["price"] = s.get("price") if s.get("price") not in (None, "") else ""
    log = s.get("log") if isinstance(s.get("log"), list) else []
    log = [e for e in log if isinstance(e, dict)]
    log = [dict({"t": num(e.get("t")), "d": round(num(e.get("d"))), "k": str(e.get("k") or "")[:20]},
                **({"j": str(e["j"])[:60]} if e.get("j") else {})) for e in log]
    s["printerTag"] = str(s.get("printerTag") or "")[:80]
    s["weighPending"] = bool(s.get("weighPending"))
    log.sort(key=lambda e: e["t"])
    s["log"] = log[-MAX_LOG:]
    return s


def add_log(s, d, kind):
    s.setdefault("log", []).append({"t": now_ms(), "d": int(d), "k": kind})
    s["log"] = s["log"][-MAX_LOG:]


def spool_name(s):
    return " ".join(x for x in (s.get("brand"), color_label(s)) if x) or "Spule"


def tag_json(s, brand=True):
    d = {"sm_id": s["id"], "color_hexcode": s.get("hex", "#888888").lstrip("#").upper(), "type": s.get("material", "PLA")}
    if brand:
        d["brand"] = s.get("brand", "")
    return json.dumps(d, separators=(",", ":"), ensure_ascii=False)


# ---------- Waagen ----------
def device_state(name):
    return devices.setdefault(name, {
        "name": name, "w": 0.0, "stable": False, "cal": False, "uid": "", "payload": "", "nfc": False,
        "last": 0.0, "stableSince": 0.0, "booked": False, "spool": "", "cmds": [], "pending": "",
        "msg": "", "msgAt": 0.0, "ip": "", "fw": "",
    })


def say(d, msg):
    d["msg"], d["msgAt"] = msg, time.time()


def resolve(uid, payload):
    if payload and get_spool(payload):
        return payload
    if uid:
        for s in all_spools():
            if s.get("nfc", "").upper() == uid.upper():
                return s["id"]
    return ""


def book(d, sid, automatic):
    with lock:
        s = get_spool(sid)
        if not s:
            return False, "Spule nicht gefunden"
        if d["w"] < MIN_WEIGHT_G:
            return False, "Waage ist leer"
        if not d["cal"]:
            return False, "Waage ist nicht kalibriert"
        tare = num(s.get("tare"))
        if automatic and tare > 0 and d["w"] < tare - 5:
            d["skip"] = True     # leichter als die leere Spule: liegt etwas anderes auf der Waage
            return False, f"{spool_name(s)}: leichter als die leere Spule – nicht gebucht"
        rem = max(0, round(d["w"] - tare))
        old = round(num(s.get("remaining")))
        diff = rem - old
        d["booked"] = True
        if automatic and abs(diff) < int(setting("minDelta", 2)):
            return True, f"{spool_name(s)}: unverändert {rem} g"
        s["remaining"], s["updated"], s["weighPending"] = rem, now_ms(), False
        if diff:
            add_log(s, diff, "waage")
        put_spool(s)
        return True, f"{spool_name(s)}: {rem} g gebucht ({diff:+d} g)"


def queue(d, cmd):
    cmd["id"] = secrets.token_hex(4)
    d["cmds"].append(cmd)
    return cmd["id"]


def handle_report(r, ip):
    name = str(r.get("device") or "waage")[:40]
    with lock:
        d = device_state(name)
        # Ergebnisse ausgeführter Befehle
        for res in r.get("done") or []:
            if not isinstance(res, dict):
                continue
            if res.get("type") == "write":
                d["pending"] = ""
                if res.get("ok"):
                    s = get_spool(str(res.get("spool", "")))
                    uid = str(res.get("uid", "")).upper()[:40]
                    if s and uid:
                        for o in all_spools():   # UID nur einer Spule zuordnen
                            if o["id"] != s["id"] and o.get("nfc", "").upper() == uid:
                                o["nfc"] = ""
                                put_spool(o, bump=False)
                        s["nfc"], s["updated"] = uid, now_ms()
                        put_spool(s)
                    d["booked"] = False
            if res.get("type") == "ota":
                d["ota"] = str(res.get("msg") or ("Update gestartet" if res.get("ok") else "Update fehlgeschlagen"))[:200]
            if res.get("msg"):
                say(d, str(res["msg"])[:200])

        uid = str(r.get("uid") or "").upper()[:40]
        if uid != d["uid"]:
            d["booked"] = False
        stable = bool(r.get("stable"))
        if stable and not d["stable"]:
            d["stableSince"] = time.time()
        d.update(w=num(r.get("w")), stable=stable, cal=bool(r.get("cal")), uid=uid,
                 payload=str(r.get("payload") or "")[:60], nfc=bool(r.get("nfc")), last=time.time(), ip=ip,
                 fw=str(r.get("fw") or "")[:20], up=int(num(r.get("up"))), rst=str(r.get("rst") or "")[:30])
        new_spool = resolve(uid, d["payload"])
        if d["w"] < MIN_WEIGHT_G or new_spool != d["spool"]:
            d["booked"] = False
            d["skip"] = False
        d["spool"] = new_spool

        # Automatisch buchen
        if (setting("autoBook", True) and d["spool"] and not d["booked"] and not d.get("skip") and d["stable"] and d["cal"]
                and d["w"] >= MIN_WEIGHT_G and time.time() - d["stableSince"] >= STABLE_HOLD_S):
            ok, msg = book(d, d["spool"], True)
            say(d, msg)

        cmds, d["cmds"] = d["cmds"], []
        resp = {"cmds": cmds, "booked": d["booked"], "spool": None}
        s = get_spool(d["spool"]) if d["spool"] else None
        if s:
            net = num(s.get("net"), 1000) or 1000
            resp["spool"] = {"brand": s.get("brand", ""), "name": f"{s.get('material', '')} {color_label(s)}".strip(),
                             "remaining": round(num(s.get("remaining"))), "hex": s.get("hex", "#888888"),
                             "pct": max(0, min(100, round(num(s.get("remaining")) / net * 100))),
                             "tare": round(num(s.get("tare")))}
        if time.time() - d["msgAt"] < 8:
            resp["msg"] = d["msg"]
        return resp


def pick_device(name):
    with lock:
        live = sorted(devices.values(), key=lambda x: -x["last"])
        if name and name in devices:
            return devices[name], live
        return (live[0] if live else None), live


def scale_status(name):
    d, live = pick_device(name)
    out = {"rev": rev, "auto": setting("autoBook", True), "devices": [x["name"] for x in live]}
    if not d:
        out.update(online=False)
        return out
    out.update(device=d["name"], online=time.time() - d["last"] < OFFLINE_AFTER_S, w=round(d["w"], 1),
               stable=d["stable"], cal=d["cal"], uid=d["uid"], spool=d["spool"], payload=d["payload"],
               booked=d["booked"], nfc=d["nfc"], pending=d["pending"], lastSeen=d["last"] * 1000)
    if time.time() - d["msgAt"] < 8:
        out["msg"] = d["msg"]
    return out


# ---------- HTTP ----------
class ApiError(Exception):
    def __init__(self, code, msg):
        super().__init__(msg)
        self.code = code


class Handler(BaseHTTPRequestHandler):
    server_version = "Filamentor/" + VERSION

    def log_message(self, fmt, *args):
        if os.environ.get("ACCESS_LOG"):
            super().log_message(fmt, *args)

    def send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        if "Cache-Control" not in (extra or {}):
            self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(data)

    def raw_body(self, limit):
        n = int(self.headers.get("Content-Length") or 0)
        if n > limit:
            raise ApiError(413, "Datei zu groß")
        return self.rfile.read(n)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX_BODY:
            raise ApiError(413, "Zu groß")
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except json.JSONDecodeError:
            raise ApiError(400, "Ungültiges JSON")

    def authorized_user(self):
        if not APP_PASSWORD:
            return True
        if session_ok(self.cookie(SESSION_COOKIE)):
            return True
        h = self.headers.get("Authorization", "")
        if h.startswith("Basic "):
            try:
                pw = base64.b64decode(h[6:]).decode().split(":", 1)[1]
                return hmac.compare_digest(pw, APP_PASSWORD)
            except Exception:
                return False
        return False

    def cookie(self, name):
        for part in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == name:
                return v
        return ""

    def authorized_device(self):
        return not DEVICE_TOKEN or hmac.compare_digest(self.headers.get("X-Token", ""), DEVICE_TOKEN)

    def route(self, method):
        u = urlparse(self.path)
        path, qs = u.path.rstrip("/") or "/", parse_qs(u.query)
        if method == "GET" and path in WEB_ASSETS:   # App-Icon und Manifest: auch ohne Anmeldung (iOS lädt sie ohne Passwort)
            name, ctype = WEB_ASSETS[path]
            with open(os.path.join(HERE, "web", name), "rb") as f:
                cache = "no-cache" if name in ("sw.js", "offline.html") else "max-age=86400"
                return self.send(200, f.read(), ctype, {"Cache-Control": cache})
        if path == "/api/device/report" and method == "POST":
            if not self.authorized_device():
                raise ApiError(401, "Falscher Geräte-Token")
            return self.send(200, handle_report(self.body(), self.client_address[0]))
        if path in ("/api/labels/next", "/api/labels/done") and method == "POST":   # Druck-Brücke am PC
            if not self.authorized_device():
                raise ApiError(401, "Falscher Geräte-Token")
            b = self.body()
            if path == "/api/labels/next":
                j = labelprint.bridge.next(b)
                return self.send(200, j or {"id": None})
            return self.send(200, {"ok": labelprint.bridge.done(str(b.get("id", "")), bool(b.get("ok")), b.get("msg", ""))})
        if path == "/api/firmware/waage.bin" and method == "GET":
            if not (self.authorized_device() if DEVICE_TOKEN else True) and not (APP_PASSWORD and self.authorized_user()):
                raise ApiError(401, "Falscher Geräte-Token")
            if not firmware.meta():
                raise ApiError(404, "Keine Firmware hochgeladen")
            with open(firmware.bin, "rb") as f:
                return self.send(200, f.read(), "application/octet-stream",
                                 {"X-Firmware-Version": firmware.meta()["version"], "X-Firmware-MD5": firmware.meta()["md5"]})
        if path == "/api/login" and method == "POST":
            b = self.body()
            ip = self.client_address[0]
            if not login_allowed(ip):
                return self.send(429, {"error": "Zu viele Versuche – bitte kurz warten"})
            if not APP_PASSWORD or hmac.compare_digest(str(b.get("password", "")), APP_PASSWORD):
                login_fails.pop(ip, None)
                days = 180 if b.get("keep", True) else 0
                return self.send(200, {"ok": True}, extra={"Set-Cookie": session_cookie(days)})
            login_fails.setdefault(ip, []).append(time.time())
            time.sleep(0.8)
            return self.send(401, {"error": "Passwort falsch"})
        if path == "/api/logout" and method == "POST":
            return self.send(200, {"ok": True}, extra={"Set-Cookie": f"{SESSION_COOKIE}=; Path=/; Max-Age=0; HttpOnly; SameSite=Lax"})
        if not self.authorized_user():
            # Browser: sofort die eigene Anmeldeseite (kein Warten auf die Passwort-Abfrage des Browsers)
            if method == "GET" and not path.startswith("/api/"):
                with open(os.path.join(HERE, "web", "login.html"), "rb") as f:
                    return self.send(200, f.read(), "text/html; charset=utf-8")
            if self.headers.get("X-Filamentor"):
                return self.send(401, {"error": "Anmeldung nötig"})
            return self.send(401, {"error": "Anmeldung nötig"}, extra={"WWW-Authenticate": 'Basic realm="Filamentor"'})

        dev = (qs.get("device") or [""])[0]
        if method == "GET":
            if path == "/":
                with open(INDEX, "rb") as f:
                    return self.send(200, f.read(), "text/html; charset=utf-8")
            if path == "/api/spools":
                return self.send(200, all_spools())
            if path in ("/api/events", "/api/events.csv"):
                f = {k: (qs.get(k) or [""])[0] for k in ("days", "dir", "src", "q", "spool")}
                f["days"] = num(f["days"], 0)
                if path.endswith(".csv"):
                    return self.send(200, evlog.csv(f), "text/csv; charset=utf-8",
                                     {"Content-Disposition": f"attachment; filename=filamentor_protokoll_{time.strftime('%Y%m%d_%H%M')}.csv"})
                return self.send(200, evlog.query(f, num((qs.get("limit") or [""])[0], 200), (qs.get("before") or [""])[0] or None))
            stamp = time.strftime("%Y%m%d_%H%M")
            if path == "/api/export":
                return self.send(200, all_spools(), extra={"Content-Disposition": f"attachment; filename=filamentor_{stamp}.json"})
            if path == "/api/export.csv":
                return self.send(200, export_csv(), "text/csv; charset=utf-8",
                                 {"Content-Disposition": f"attachment; filename=filamentor_{stamp}.csv"})
            if path == "/api/export.db":
                return self.send(200, export_db(), "application/vnd.sqlite3",
                                 {"Content-Disposition": f"attachment; filename=filamentor_{stamp}.db"})
            if path == "/api/scale":
                return self.send(200, scale_status(dev))
            if path == "/api/printers":
                return self.send(200, hub.overview())
            if path == "/api/readers":
                return self.send(200, readers.list())
            if path.startswith("/api/ofd/"):
                a = lambda k: (qs.get(k) or [""])[0]
                try:
                    if path == "/api/ofd/brands":
                        return self.send(200, catalog.brands())
                    if path == "/api/ofd/materials":
                        return self.send(200, catalog.materials(a("b")))
                    if path == "/api/ofd/filaments":
                        return self.send(200, catalog.filaments(a("b"), a("m")))
                    if path == "/api/ofd/filament":
                        return self.send(200, catalog.filament(a("b"), a("m"), a("f")))
                    if path == "/api/ofd/variant":
                        return self.send(200, catalog.variant(a("b"), a("m"), a("f"), a("v")))
                    if path == "/api/ofd/status":
                        sp = all_spools()
                        return self.send(200, {"linked": sum(1 for s in sp if isinstance(s.get("ofd"), dict)), "spools": len(sp),
                                               "last": setting("ofdLast", None), "auto": setting("ofdAuto", True), "source": ofd.BASE})
                    if path == "/api/ofd/suggest":
                        brands = catalog.brands()
                        out = []
                        for s in all_spools():
                            if isinstance(s.get("ofd"), dict) or s.get("remaining", 0) <= 0:
                                continue
                            try:
                                sg = catalog.suggest(s, brands)
                            except ofd.OfdError:
                                sg = None
                            if sg:
                                out.append(dict(sg, id=s["id"], name=spool_name(s), material=s.get("material")))
                        return self.send(200, out)
                except ofd.OfdError as e:
                    raise ApiError(502, str(e))
                raise ApiError(404, "Nicht gefunden")
            if path == "/api/printers/debug":
                return self.send(200, hub.debug())
            if path == "/api/jobs":
                return self.send(200, list(reversed(setting("jobs", []) or []))[:50])
            if path == "/api/backups":
                return self.send(200, backups.listing())
            if path == "/api/backups/file":
                name = (qs.get("name") or [""])[0]
                with open(backups.path(name), "rb") as f:
                    return self.send(200, f.read(), "application/vnd.sqlite3", {"Content-Disposition": f"attachment; filename={name}"})
            if path == "/api/firmware":
                return self.send(200, {"firmware": firmware.meta(), "devices": device_list()})
            if path == "/api/update":
                return self.send(200, dict(updater.info(), password=bool(APP_PASSWORD)))
            if path == "/api/update/check":
                return self.send(200, updater.check())
            if path == "/api/devices/token":
                return self.send(200, {"token": DEVICE_TOKEN})
            if path == "/api/labels/printer":
                if label_mode() == "bridge":
                    return self.send(200, dict(labelprint.bridge.status(), mode="bridge", labels=labelprint.label_info()))
                dev_path = label_device()
                return self.send(200, dict(labelprint.status(dev_path), mode="nas", device=dev_path, labels=labelprint.label_info()))
            if path == "/api/labels/bridge.zip":
                srv = (qs.get("server") or [""])[0].strip() or f"http://{self.headers.get('Host', '')}"
                if not re.fullmatch(r"https?://[\w.\-:\[\]]{1,120}", srv):
                    raise ApiError(400, "Server-Adresse ungültig")
                data = labelprint.bridge_zip(srv, DEVICE_TOKEN, (qs.get("printer") or [""])[0][:80])
                return self.send(200, data, "application/zip",
                                 {"Content-Disposition": 'attachment; filename="Filamentor-Druckbruecke.zip"'})
            if path == "/api/labels/job":
                return self.send(200, labelprint.bridge.job((qs.get("id") or [""])[0]))
            if path == "/api/settings":
                devs = device_list()
                return self.send(200, {"autoBook": setting("autoBook", True), "minDelta": setting("minDelta", 2),
                                       "spools": len(all_spools()), "devices": devs, "token": bool(DEVICE_TOKEN),
                                       "tarePresets": tare_presets(), "labelDevice": label_device(), "labelMode": label_mode(), "mail": mail_cfg(public=True),
                                       "password": bool(APP_PASSWORD), "version": VERSION})
            raise ApiError(404, "Nicht gefunden")

        if path == "/api/firmware/upload":
            return self.send(200, firmware.save(self.raw_body(8 * 1024 * 1024)))
        if path == "/api/update/upload":
            if not APP_PASSWORD:
                raise ApiError(403, "Updates per Datei gehen nur mit Passwortschutz: APP_PASSWORD in docker-compose.yml setzen")
            res = updater.install_zip(self.raw_body(maintenance.MAX_APP_ZIP), lambda: backups.create("vor-update"))
            updater.restart_later()
            return self.send(200, res)
        if path == "/api/import/file":
            dry = (qs.get("dry") or ["0"])[0] == "1"
            archived = (qs.get("archived") or ["0"])[0] == "1"
            return self.send(200, import_file(self.raw_body(MAX_IMPORT), dry, not archived))

        b = self.body()
        if path == "/api/devices/link":
            return self.send(200, link_device(str(b.get("ip") or "").strip(), str(b.get("server") or "").strip(), b.get("name")))
        if path == "/api/spools":
            s = sanitize(b)
            s["updated"] = now_ms()
            put_spool(s)
            return self.send(200, s)
        if path == "/api/spools/reorder":
            old = get_spool(str(b.get("id", "")))
            if not old:
                raise ApiError(404, "Nicht gefunden")
            n = {k: v for k, v in old.items() if k not in ("log", "nfc", "restock", "reordered", "printerTag", "weighPending", "order",
                                                            "replaces", "prevLoc", "arrived", "updated", "ofd")}
            n.update(id=secrets.token_hex(6), remaining=round(num(old.get("net"), 1000)), location=ORDERED, ordered=now_ms(),
                     bought=time.strftime("%Y-%m-%d"), notes="Nachbestellung" + (f" · {old['notes']}" if old.get("notes") else ""))
            n = sanitize(n)
            link_reorder(n, old)
            n["updated"] = now_ms()
            put_spool(n, ev={"k": "neu", "src": "App", "note": "Nachbestellt"})
            return self.send(200, n)
        if path == "/api/spools/arrived":
            sp = get_spool(str(b.get("id", "")))
            if not sp:
                raise ApiError(404, "Nicht gefunden")
            return self.send(200, arrived(sp))
        if path == "/api/spools/cancelorder":
            sp = get_spool(str(b.get("id", "")))
            if not sp:
                raise ApiError(404, "Nicht gefunden")
            cancel_order(sp)
            return self.send(200, sp)
        if path == "/api/spools/restock":
            sp = get_spool(str(b.get("id", "")))
            if not sp:
                raise ApiError(404, "Nicht gefunden")
            sp["restock"] = now_ms() if b.get("on") else 0
            put_spool(sp)
            return self.send(200, sp)
        if path == "/api/spools/delete":
            if not delete_spool(str(b.get("id", ""))):
                raise ApiError(404, "Nicht gefunden")
            return self.send(200, {})
        if path == "/api/import":
            if not isinstance(b, list):
                raise ApiError(400, "Liste erwartet")
            n = 0
            for o in b:
                try:
                    put_spool(sanitize(o), bump=False, ev={"k": "import", "src": "Import"})
                    n += 1
                except ValueError:
                    pass
            put_spool_rev()
            return self.send(200, {"imported": n})
        if path == "/api/printers":
            typ = b.get("type")
            if typ not in ("bambu", "creality", "snapmaker"):
                raise ApiError(400, "Druckertyp fehlt")
            host = str(b.get("host") or "").strip()
            if not re.match(r"^[A-Za-z0-9.\-:]{1,100}$", host):
                raise ApiError(400, "IP-Adresse oder Hostname des Druckers fehlt")
            pid = str(b.get("id") or "")
            cfg = {"id": pid if ID_RE.match(pid) else "p" + secrets.token_hex(3), "type": typ,
                   "name": str(b.get("name") or {"bambu": "Bambu Lab", "creality": "Creality", "snapmaker": "Snapmaker U1"}[typ])[:60], "host": host,
                   "serial": re.sub(r"[^A-Za-z0-9]", "", str(b.get("serial") or ""))[:40].upper(),
                   "code": str(b.get("code") or "").strip()[:80], "enabled": b.get("enabled", True) is not False}
            if "nozzles" in b:
                cfg["nozzles"] = printers.clean_nozzles(b.get("nozzles"))
            if typ == "bambu" and not cfg["serial"]:
                raise ApiError(400, "Seriennummer fehlt (steht am Drucker unter Einstellungen → Gerät)")
            hub.save_config(cfg)
            return self.send(200, {"id": cfg["id"]})
        if path == "/api/printers/delete":
            hub.delete(str(b.get("id", "")))
            return self.send(200, {})
        if path == "/api/jobs/book":
            sid = str(b.get("spool") or "")
            try:
                return self.send(200, hub.book_line(str(b.get("printer") or ""), num(b.get("start")), int(num(b.get("idx"), -1)), sid))
            except KeyError as e:
                raise ApiError(404, e.args[0])
            except ValueError as e:
                raise ApiError(409, str(e))
        if path == "/api/readers/report":
            try:
                return self.send(200, {"id": readers.report(b, self.client_address[0])})
            except ValueError as e:
                raise ApiError(400, str(e))
        if path == "/api/readers/scan":
            uid, sid = str(b.get("uid") or "")[:40], str(b.get("spool") or "")
            s = get_spool(sid) if sid else None
            readers.add(b.get("reader"), {"k": "scan", "uid": uid, "spool": s["id"] if s else "",
                                          "name": spool_label(s) if s else "", "hex": (s or {}).get("hex") or ""},
                        self.client_address[0])
            return self.send(200, {"known": bool(s)})
        if path == "/api/readers/delete":
            try:
                readers.delete(b.get("id"))
            except KeyError as e:
                raise ApiError(404, e.args[0])
            return self.send(200, {})
        if path == "/api/printers/assign":
            pid, key, sid = str(b.get("printer", "")), str(b.get("slot", ""))[:20], str(b.get("spool") or "")
            if pid not in {p["id"] for p in hub.configs()}:
                raise ApiError(404, "Drucker nicht gefunden")
            if sid and not get_spool(sid):
                raise ApiError(404, "Spule nicht gefunden")
            conn = hub.conns.get(pid)
            tag = next((x["tag"] for x in (conn.status.get("slots") if conn else []) or [] if x["key"] == key), "")
            if b.get("nozzle") is not None:      # Düse prüfen, bevor etwas gespeichert wird
                cfg = next(p for p in hub.configs() if p["id"] == pid)
                if b["nozzle"] and str(b["nozzle"]) not in {n["id"] for n in hub.nozzles(cfg)}:
                    raise ApiError(400, "Düse gibt es an diesem Drucker nicht")
            hub.assign(pid, key, sid, tag or None)
            if b.get("nozzle") is not None:
                hub.set_nozzle(pid, key, str(b["nozzle"]))
            if b.get("reader"):                  # Zuweisung vom NFC-Wandleser: im Verlauf des Geräts vermerken
                cfg = next(p for p in hub.configs() if p["id"] == pid)
                slot = next((x["label"] for x in (conn.status.get("slots") if conn else []) or [] if x["key"] == key), key)
                nz = next((f"{n.get('name') or n['id']} · {n.get('diameter')} mm" for n in hub.nozzles(cfg) if n["id"] == str(b.get("nozzle") or "")), "")
                s = get_spool(sid) if sid else None
                readers.add(b["reader"], {"k": "assign", "printer": cfg.get("name") or "Drucker", "slot": slot, "nozzle": nz,
                                          "spool": sid, "name": spool_label(s) if s else "", "hex": (s or {}).get("hex") or ""},
                            self.client_address[0])
            return self.send(200, {})
        if path == "/api/printers/nozzle":
            try:
                hub.set_nozzle(str(b.get("printer", "")), str(b.get("slot", "")), str(b.get("nozzle") or ""))
            except ValueError as e:
                raise ApiError(404 if "Drucker" in str(e) else 400, str(e))
            return self.send(200, {})
        if path == "/api/backups/now":
            return self.send(200, {"name": backups.create("manuell")})
        if path == "/api/backups/restore":
            return self.send(200, backups.restore(b.get("name")))
        if path == "/api/update/install":
            res = updater.install_online(lambda: backups.create("vor-update"))
            updater.restart_later()
            return self.send(200, res)
        if path == "/api/update/reset":
            res = updater.reset()
            updater.restart_later()
            return self.send(200, res)
        if path == "/api/firmware/install":
            fw = firmware.meta()
            if not fw:
                raise ApiError(409, "Zuerst eine Firmware-Datei hochladen")
            with lock:
                d = devices.get(str(b.get("device", "")))
                if not d or time.time() - d["last"] >= OFFLINE_AFTER_S:
                    raise ApiError(409, "Waage ist offline")
                if not d["fw"]:
                    raise ApiError(409, "Diese Waage hat noch eine Firmware ohne WLAN-Update. Einmal per Webinstaller (USB) flashen.")
                queue(d, {"type": "ota", "url": "/api/firmware/waage.bin", "version": fw["version"], "md5": fw["md5"],
                          "size": fw["size"]})
                d["ota"] = f"Update auf {fw['version']} angefordert …"
                say(d, d["ota"])
            return self.send(200, {})
        if path.startswith("/api/ofd/"):
            try:
                if path == "/api/ofd/link":
                    s = get_spool(str(b.get("id") or ""))
                    if not s:
                        raise ApiError(404, "Spule nicht gefunden")
                    link = {k: str(b.get(k) or "") for k in ("b", "m", "f", "v", "size")}
                    ch = catalog.apply(s, link)
                    put_spool(sanitize(s))
                    put_spool_rev()
                    return self.send(200, {"spool": get_spool(s["id"]), "changed": sorted(ch)})
                if path == "/api/ofd/unlink":
                    s = get_spool(str(b.get("id") or ""))
                    if not s:
                        raise ApiError(404, "Spule nicht gefunden")
                    s.pop("ofd", None)
                    put_spool(sanitize(s))
                    put_spool_rev()
                    return self.send(200, {})
                if path == "/api/ofd/sync":
                    return self.send(200, ofd_sync())
                if path == "/api/ofd/auto":
                    set_setting("ofdAuto", bool(b.get("on")))
                    return self.send(200, {})
            except ofd.OfdError as e:
                raise ApiError(502, str(e))
            raise ApiError(404, "Nicht gefunden")
        if path == "/api/settings":
            if isinstance(b.get("autoBook"), bool):
                set_setting("autoBook", b["autoBook"])
            if "minDelta" in b:
                set_setting("minDelta", max(0, min(100, int(num(b["minDelta"], 2)))))
            if "tarePresets" in b:
                set_setting("tarePresets", tare_presets(b["tarePresets"]))
            if isinstance(b.get("mail"), dict):
                set_mail_cfg(b["mail"])
            if b.get("labelMode") in ("bridge", "nas"):
                set_setting("labelMode", b["labelMode"])
            if "labelDevice" in b:
                v = str(b["labelDevice"] or "").strip() or labelprint.DEFAULT_DEVICE
                if not re.fullmatch(r"/dev/[\w./-]{1,60}", v) or ".." in v:
                    raise ApiError(400, "Gerätepfad muss mit /dev/ beginnen, z. B. /dev/usb/lp0")
                set_setting("labelDevice", v)
            return self.send(200, {})
        if path == "/api/mail/check":
            try:
                return self.send(200, mail_check())
            except (OSError, ValueError, imaplib.IMAP4.error, ssl.SSLError) as e:
                raise ApiError(400, mail_error(e))
        if path == "/api/labels/print":
            try:
                if label_mode() == "bridge":
                    return self.send(200, labelprint.bridge.submit(str(b.get("label", "")), b.get("data"), b.get("w"), b.get("h"),
                                                                   b.get("copies", 1), b.get("length")))
                return self.send(200, labelprint.print_label(label_device(), str(b.get("label", "")), b.get("data"),
                                                             b.get("w"), b.get("h"), b.get("copies", 1), b.get("length")))
            except (labelprint.LabelError, ValueError, TypeError) as e:
                raise ApiError(400, str(e))

        # Befehle an eine Waage
        d, _ = pick_device(dev)
        if not d:
            raise ApiError(409, "Keine Waage verbunden")
        online = time.time() - d["last"] < OFFLINE_AFTER_S
        with lock:
            if path == "/api/book":
                if not online:
                    raise ApiError(409, "Waage ist offline")
                ok, msg = book(d, str(b.get("id") or d["spool"]), False)
                say(d, msg)
                return self.send(200 if ok else 400, {"msg": msg, "error": None if ok else msg})
            if path == "/api/nfc/assign":
                if not d["uid"] or not online:
                    raise ApiError(400, "Kein Tag auf dem Leser")
                s = get_spool(str(b.get("id", "")))
                if not s:
                    raise ApiError(404, "Spule nicht gefunden")
                for o in all_spools():
                    if o["id"] != s["id"] and o.get("nfc", "").upper() == d["uid"]:
                        o["nfc"] = ""
                        put_spool(o, bump=False)
                s["nfc"], s["updated"] = d["uid"], now_ms()
                put_spool(s)
                d["spool"], d["booked"] = s["id"], False
                say(d, "Tag zugewiesen")
                return self.send(200, {})
            if not online:
                raise ApiError(409, "Waage ist offline")
            if path == "/api/tare":
                queue(d, {"type": "tare"})
                say(d, "Tara wird gesetzt …")
                return self.send(200, {})
            if path == "/api/calibrate":
                g = num(b.get("grams"))
                if g < 10:
                    raise ApiError(400, "Referenzgewicht mind. 10 g")
                queue(d, {"type": "calibrate", "grams": g})
                say(d, "Kalibriere …")
                return self.send(200, {})
            if path == "/api/nfc/write":
                s = get_spool(str(b.get("id", "")))
                if not s:
                    raise ApiError(404, "Spule nicht gefunden")
                if not d["nfc"]:
                    raise ApiError(503, "Waage hat keinen NFC-Leser")
                j = tag_json(s)
                if len(j.encode()) > 120:
                    j = tag_json(s, brand=False)
                queue(d, {"type": "write", "spool": s["id"], "json": j})
                d["pending"] = s["id"]
                say(d, "Tag jetzt auflegen …")
                return self.send(200, {})
            if path == "/api/nfc/cancel":
                queue(d, {"type": "cancel"})
                d["pending"] = ""
                return self.send(200, {})
        raise ApiError(404, "Nicht gefunden")

    def handle_any(self, method):
        try:
            self.route(method)
        except (ApiError, MaintError) as e:
            self.send(e.code, {"error": str(e)})
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:  # noqa: BLE001
            self.send(500, {"error": f"Serverfehler: {e}"})

    def do_GET(self):
        self.handle_any("GET")

    def do_POST(self):
        self.handle_any("POST")


CSV_COLS = [("id", "ID"), ("brand", "Hersteller"), ("material", "Material"), ("colorName", "Farbe"), ("hex", "Farbcode"),
            ("diameter", "Durchmesser mm"), ("net", "Netto g"), ("tare", "Leerspule g"), ("remaining", "Rest g"),
            ("percent", "Füllstand %"), ("location", "Lagerort"), ("temp", "Düsentemperatur"), ("bedTemp", "Betttemperatur"), ("price", "Preis €"),
            ("bought", "Kaufdatum"), ("nfc", "NFC-Tag"), ("notes", "Notizen"), ("updated", "Geändert")]


def export_csv():
    """CSV für Excel (deutsch): Semikolon, Dezimalkomma, UTF-8 mit BOM."""
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";", lineterminator="\r\n")
    w.writerow([label for _, label in CSV_COLS])
    for s in sorted(all_spools(), key=lambda x: (x.get("brand", ""), x.get("material", ""), x.get("colorName", ""))):
        row = []
        for k, _ in CSV_COLS:
            if k == "percent":
                v = round(num(s.get("remaining")) / num(s.get("net"), 1) * 100) if num(s.get("net")) else ""
            elif k == "updated":
                v = time.strftime("%Y-%m-%d %H:%M", time.localtime(num(s.get("updated")) / 1000)) if s.get("updated") else ""
            else:
                v = s.get(k, "")
            if isinstance(v, float):
                v = f"{v:g}".replace(".", ",")
            elif k == "diameter":
                v = str(v).replace(".", ",")   # sonst macht Excel ein Datum daraus
            v = str(v)
            if v[:1] in ("=", "+", "-", "@") and k not in ("net", "tare", "remaining", "price", "percent"):
                v = "'" + v   # keine Formeln in Excel ausführen
            row.append(v)
        w.writerow(row)
    return ("\ufeff" + buf.getvalue()).encode("utf-8")


def export_db():
    """Konsistente Kopie der SQLite-Datenbank."""
    with tempfile.TemporaryDirectory() as d:
        path = os.path.join(d, "export.db")
        dst = sqlite3.connect(path)
        with lock:
            con.backup(dst)
        dst.close()
        with open(path, "rb") as f:
            return f.read()


def import_file(raw, dry, skip_archived):
    try:
        fmt, items, info = detect_and_convert(raw, skip_archived)
    except ImportFormatError as e:
        raise ApiError(400, str(e))
    spools, new, upd = [], 0, 0
    for o in items:
        try:
            s = sanitize(o)
        except ValueError:
            continue
        old = get_spool(s["id"])
        if old:
            upd += 1
            if old.get("log") and not s.get("log"):
                s["log"] = old["log"]
        else:
            new += 1
            if not s["log"]:
                add_log(s, s["remaining"], "import")
        spools.append(s)
    res = {"format": fmt, "count": len(spools), "new": new, "updated": upd, "skipped": info.get("skipped", 0),
           "sample": [f"{s['brand']} {s['material']} {s['colorName']} – {s['remaining']} g".strip() for s in spools[:8]]}
    if not dry:
        now = now_ms()
        for s in spools:
            s["updated"] = now
            put_spool(s, bump=False, ev={"k": "import", "src": "Import"})
        put_spool_rev()
    return res


def put_spool_rev():
    global rev
    with lock:
        rev += 1


def link_device(ip, server, name=""):
    """Trägt Server-Adresse und Geräte-Token auf der Einrichtungsseite einer Waage ein (WLAN bleibt unverändert)."""
    import ipaddress
    import urllib.error
    import urllib.request
    from urllib.parse import urlencode
    try:
        addr = ipaddress.ip_address(ip)
    except ValueError:
        raise ApiError(400, "Bitte eine IP-Adresse wie 192.168.178.60 eingeben")
    if addr.version != 4 or not (addr.is_private or addr.is_link_local):
        raise ApiError(400, "Nur Waagen im eigenen Netz (z. B. 192.168.x.x) können eingebunden werden")
    if not re.match(r"^https?://[A-Za-z0-9.\-]+(:\d{1,5})?$", server or ""):
        raise ApiError(400, "Server-Adresse ungültig")
    name = re.sub(r"[^A-Za-z0-9 ._\-äöüÄÖÜß]", "", str(name or ""))[:32].strip()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        page = opener.open(f"http://{ip}/", timeout=5).read(200000).decode("utf-8", "replace")
    except Exception:
        raise ApiError(502, f"Unter {ip} antwortet keine Waage – ist sie eingeschaltet und im WLAN?")
    if "Filamentor" not in page:
        raise ApiError(502, f"Unter {ip} antwortet ein anderes Gerät, keine Filamentor-Waage")
    m = re.search(r"Firmware\s*v?([0-9][0-9A-Za-z.\-]*)", page)
    data = {"server": server, "token": DEVICE_TOKEN}
    if name:
        data["name"] = name
    try:
        opener.open(urllib.request.Request(f"http://{ip}/save", data=urlencode(data).encode(), method="POST"), timeout=6).read(2000)
    except (ConnectionError, TimeoutError, urllib.error.URLError, OSError):
        pass   # die Waage startet direkt nach dem Speichern neu und bricht dabei oft die Verbindung ab
    return {"ok": True, "ip": ip, "name": name, "fw": m.group(1) if m else ""}


def device_list():
    with lock:
        return [{"name": d["name"], "ip": d["ip"], "online": time.time() - d["last"] < OFFLINE_AFTER_S,
                 "nfc": d["nfc"], "cal": d["cal"], "fw": d["fw"], "ota": d.get("ota", ""),
                 "up": d.get("up", 0), "rst": d.get("rst", "")} for d in devices.values()]


backups = maintenance.Backups(con, lock, DATA_DIR, put_spool_rev)
firmware = maintenance.Firmware(DATA_DIR)
updater = maintenance.AppUpdate(DATA_DIR, HERE, VERSION, os.environ.get("FILAMENTOR_ENTRY", os.path.abspath(__file__)))

store = SimpleNamespace(get_spool=get_spool, all_spools=all_spools, put_spool=put_spool, setting=setting,
                        set_setting=set_setting, lock=lock, now_ms=now_ms, label_job=lambda ref, job: evlog.label_job(ref, job),
                        printer_name=printer_name)
try:
    _m = evlog.migrate(all_spools(), lambda s: f"{s.get('brand') or ''} {s.get('material') or ''} {color_label(s)}".strip(), printer_name)
    if _m:
        print(f"Protokoll: {_m} Einträge aus den Spulenverläufen übernommen", flush=True)
except sqlite3.Error as e:
    print(f"Protokoll: Übernahme fehlgeschlagen: {e}", flush=True)
hub = printers.Hub(store)
catalog = ofd.Catalog(DATA_DIR)


def ofd_sync(fresh=True):
    """Gleicht alle mit der Open Filament Database verknüpften Spulen ab."""
    report = {"checked": 0, "changed": [], "errors": []}
    for s in all_spools():
        link = s.get("ofd")
        if not isinstance(link, dict) or not link.get("v"):
            continue
        report["checked"] += 1
        try:
            ch = catalog.apply(s, link, fresh)
        except ofd.OfdError as e:
            report["errors"].append({"id": s["id"], "name": spool_name(s), "error": str(e)})
            continue
        put_spool(sanitize(s), bump=bool(ch))
        if ch:
            report["changed"].append({"id": s["id"], "name": spool_name(s), "fields": sorted(ch)})
    if report["changed"]:
        put_spool_rev()
    set_setting("ofdLast", {"t": int(time.time()), "checked": report["checked"], "changed": len(report["changed"]),
                            "errors": len(report["errors"])})
    return report


def ofd_auto():
    """Prüft stündlich, ob der Katalog neu erstellt wurde – dann sofort alle verknüpften Spulen abgleichen."""
    time.sleep(60)
    while True:
        try:
            if setting("ofdAuto", True) and any(isinstance(s.get("ofd"), dict) for s in all_spools()):
                stamp = catalog.stamp()
                if stamp and stamp != setting("ofdStamp", ""):
                    print("Open Filament Database geändert (" + stamp + ") – gleiche Spulen ab", flush=True)
                    ofd_sync()
                    set_setting("ofdStamp", stamp)
        except Exception as e:  # noqa: BLE001
            print("OFD-Abgleich fehlgeschlagen:", e, flush=True)
        time.sleep(3600)


DEFAULT_TARES = [{"name": "Bambu Lab Mehrwegspule (Refill)", "g": 250}, {"name": "Sunlu Mehrwegspule (Refill)", "g": 200}]



# ---------- Anmeldung (Sitzungs-Cookie statt Passwort-Abfrage des Browsers) ----------
SESSION_COOKIE = "filamentor_s"
login_fails = {}


def _session_key():
    k = setting("sessionKey", "")
    if not k:
        k = secrets.token_hex(32)
        set_setting("sessionKey", k)
    # Passwort fließt mit ein: wird es in der docker-compose.yml geändert, sind alle alten Anmeldungen ungültig
    return hmac.new(k.encode(), APP_PASSWORD.encode(), "sha256").digest()


def session_cookie(days=180):
    exp = int(time.time() + (days or 1) * 86400)
    sig = hmac.new(_session_key(), str(exp).encode(), "sha256").hexdigest()
    age = f"; Max-Age={days * 86400}" if days else ""
    return f"{SESSION_COOKIE}={exp}.{sig}; Path=/; HttpOnly; SameSite=Lax{age}"


def session_ok(v):
    try:
        exp, sig = v.split(".", 1)
        return int(exp) > time.time() and hmac.compare_digest(sig, hmac.new(_session_key(), exp.encode(), "sha256").hexdigest())
    except (ValueError, AttributeError):
        return False


def login_allowed(ip):
    t = time.time()
    login_fails[ip] = [x for x in login_fails.get(ip, []) if t - x < 300]
    return len(login_fails[ip]) < 10


# ---------- Bestellungen per E-Mail (Bambu Lab) ----------
MAIL_DEFAULT = {"host": "imap.gmail.com", "port": 993, "user": "", "password": "", "folder": "INBOX", "auto": True, "since": ""}
mail_lock = threading.Lock()


def mail_cfg(public=False):
    c = dict(MAIL_DEFAULT, **(setting("mail", {}) or {}))
    if public:
        c["passwordSet"] = bool(c.pop("password", ""))
        c["last"] = setting("mailLast", {})
    return c


def set_mail_cfg(v):
    c = mail_cfg()
    for k in ("host", "user", "folder"):
        if k in v:
            c[k] = str(v[k] or "").strip()[:200]
    if "port" in v:
        c["port"] = int(num(v["port"], 993)) or 993
    if "auto" in v:
        c["auto"] = bool(v["auto"])
    if "since" in v:
        c["since"] = str(v["since"] or "")[:10] if re.fullmatch(r"(\d{4}-\d{2}-\d{2})?", str(v["since"] or "")) else c.get("since", "")
    if not c.get("since"):    # beim Einrichten: nur Bestellungen der letzten 14 Tage, ältere stehen meist schon im Bestand
        c["since"] = time.strftime("%Y-%m-%d", time.localtime(time.time() - 14 * 86400))
    if v.get("password"):
        c["password"] = str(v["password"]).replace(" ", "")[:200]   # Google zeigt App-Passwörter mit Leerzeichen an
    if v.get("clearPassword"):
        c["password"] = ""
    set_setting("mail", c)


def mail_error(e):
    t = str(e)
    if "AUTHENTICATIONFAILED" in t.upper() or "Invalid credentials" in t or "authentication failed" in t.lower():
        return "Anmeldung am Postfach fehlgeschlagen – bei Gmail ein App-Passwort verwenden (Google-Konto → Sicherheit → App-Passwörter)"
    if isinstance(e, (socket.gaierror, TimeoutError, ConnectionError)):
        return f"Mailserver nicht erreichbar: {t}"
    return t or e.__class__.__name__


def mail_apply(found):
    """Legt Spulen aus Bestellbestätigungen an und aktualisiert Zustellung/Storno. Gibt eine Zusammenfassung zurück."""
    orders = setting("mailOrders", {}) or {}
    presets = tare_presets()
    tare = presets[0]["g"] if presets else 250
    res = {"added": [], "delivered": [], "cancelled": []}
    since = mail_cfg().get("since", "")
    # Bestätigungen zuerst (älteste zuerst), dann Zustellungen/Stornos
    found = sorted(found, key=lambda o: (o["kind"] != "confirm", str(o.get("date") or "")))
    for o in found:
        if not o["order"]:
            continue
        d = o.get("date")
        day = d.strftime("%Y-%m-%d") if hasattr(d, "strftime") else str(d or "")[:10]
        if o["kind"] == "confirm" and since and day and day < since:
            res["older"] = res.get("older", 0) + 1
            continue
        if o["kind"] == "confirm" and o["order"] not in orders and o["items"]:
            n = 0
            for sp in mailorders.spools_from(o, tare, 250):
                s = sanitize(sp)
                s["ordered"] = now_ms()
                link_reorder(s)
                put_spool(s, ev={"k": "neu", "src": "Bestellung", "ref": o["order"], "note": f"Bambu Lab Bestellung {o['order']}"})
                n += 1
            orders[o["order"]] = {"date": str(o.get("date") or "")[:19], "spools": n}
            res["added"].append({"order": o["order"], "spools": n})
        elif o["kind"] in ("delivered", "cancelled"):
            n = 0
            for s in all_spools():
                if s.get("order") == o["order"] and s.get("location") == ORDERED:
                    arrived(s) if o["kind"] == "delivered" else cancel_order(s)
                    n += 1
            if n:
                res[o["kind"]].append({"order": o["order"], "spools": n})
    set_setting("mailOrders", orders)
    return res


def mail_check():
    with mail_lock:
        cfg = mail_cfg()
        seen = set(setting("mailSeen", []) or [])
        try:
            found, new = mailorders.fetch(cfg, 120, seen)
        except Exception as e:
            set_setting("mailLast", {"t": now_ms(), "ok": False, "msg": mail_error(e)})
            raise
        res = mail_apply(found)
        set_setting("mailSeen", (list(seen) + new)[-2000:])
        parts = []
        if res["added"]:
            parts.append(", ".join(f"{a['order']}: {a['spools']} Spulen angelegt" for a in res["added"]))
        if res["delivered"]:
            parts.append(", ".join(f"{a['order']}: {a['spools']} eingetroffen" for a in res["delivered"]))
        if res["cancelled"]:
            parts.append(", ".join(f"{a['order']}: {a['spools']} storniert" for a in res["cancelled"]))
        msg = "; ".join(parts) or f"Keine neuen Bestellungen ({len(found)} Bambu-Lab-Mails geprüft"
        if not parts:
            msg += f", {res['older']} ältere vor dem {cfg.get('since')} übersprungen)" if res.get("older") else ")"
        set_setting("mailLast", {"t": now_ms(), "ok": True, "msg": msg})
        return dict(res, ok=True, msg=msg, checked=len(found))


def mail_auto():
    time.sleep(90)
    while True:
        try:
            c = mail_cfg()
            if c.get("auto") and c.get("user") and c.get("password"):
                mail_check()
        except Exception as e:  # noqa: BLE001
            print("Bestellungen per E-Mail:", mail_error(e), flush=True)
        time.sleep(900)


def label_mode():
    return setting("labelMode", "bridge")


def label_device():
    return os.environ.get("LABEL_DEVICE") or setting("labelDevice", labelprint.DEFAULT_DEVICE)


def tare_presets(v=None):
    v = setting("tarePresets", DEFAULT_TARES) if v is None else v
    out = []
    for x in v if isinstance(v, list) else []:
        if isinstance(x, dict) and str(x.get("name") or "").strip():
            out.append({"name": str(x["name"]).strip()[:60], "g": max(0, min(2000, round(num(x.get("g"), 0))))})
    return out[:20]

def restock_migrate(days=14):
    """Einmalig: Spulen, die in den letzten Tagen leer geworden sind (vor der Nachkaufliste), nachtragen."""
    if setting("restockMigrated", False):
        return
    cut = now_ms() - days * 86400000
    n = 0
    for sp in all_spools():
        if round(num(sp.get("remaining"))) <= 0 and not num(sp.get("restock")):
            t = max([num(e.get("t")) for e in sp.get("log") or [] if isinstance(e, dict)] or [num(sp.get("updated"))])
            if t >= cut:
                sp["restock"] = t
                with lock:
                    con.execute("INSERT OR REPLACE INTO spools (id, data) VALUES (?, ?)", (sp["id"], json.dumps(sp, ensure_ascii=False)))
                    con.commit()
                n += 1
    set_setting("restockMigrated", True)
    if n:
        print(f"Nachkaufliste: {n} kürzlich leer gewordene Spule(n) eingetragen", flush=True)


if __name__ == "__main__":
    restock_migrate()
    hub.start_all()
    backups.start()
    threading.Thread(target=ofd_auto, daemon=True, name="ofd").start()
    threading.Thread(target=mail_auto, daemon=True, name="mail").start()
    srv = ThreadingHTTPServer(("0.0.0.0", PORT), Handler)
    maintenance.started_ok(DATA_DIR)
    print(f"Filamentor {VERSION} läuft auf Port {PORT} – Daten in {DATA_DIR}"
          + (" (installiertes Update)" if updater.running_update else ""), flush=True)
    if not DEVICE_TOKEN:
        print("Hinweis: DEVICE_TOKEN ist nicht gesetzt – jedes Gerät im Netz darf Waagendaten senden.", flush=True)
    srv.serve_forever()
