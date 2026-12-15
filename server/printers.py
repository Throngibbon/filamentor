"""Druckeranbindung für Filamentor – nur Python-Standardbibliothek.

Bambu Lab (X1, P1, P2S, X2D, H2D …):
  * Status per MQTT über TLS (Port 8883, Benutzer "bblp", Passwort = LAN-Zugangscode)
  * Verbrauch pro Filament aus der Druckdatei (3MF → Metadata/slice_info.config, used_g),
    die per FTPS (Port 990) vom Drucker geholt wird. Klappt sicher im LAN-only-Modus mit
    Entwicklermodus.
  * Ersatzwege: Rest-%-Differenz bei Bambu-RFID-Spulen, sonst "bitte wiegen".

Creality K1 / K1C / K1 Max / K1 SE, K2 / K2 Plus / K2 Pro, Hi – mit CFS/CFS-C oder Spulenhalter:
  * Lokaler WebSocket ws://<ip>:9999 (Unterprotokoll "wsslicer"), ohne Root. K1 und K2 sprechen dasselbe Protokoll.
  * usedMaterialLength (mm, laufend) wird dem gerade aktiven CFS-Slot zugerechnet, ohne CFS dem Spulenhalter.

Snapmaker U1 (vier Werkzeugköpfe, Klipper + Moonraker):
  * Moonraker-HTTP-API im LAN (Port 7125 oder 80), optional mit API-Schlüssel.
  * Laufend: print_stats.filament_used wird dem aktiven Werkzeugkopf (toolhead.extruder) zugerechnet.
  * Am Ende, wenn möglich exakt: Gewichte pro Filament aus den G-Code-Metadaten (filament_weights).
  * Spulendaten der Köpfe aus filament_detect (Snapmaker-RFID).
"""
import urllib.error
import urllib.parse
import urllib.request
import base64
import ftplib
import io
import json
import math
import os
import re
import socket
import ssl
import struct
import threading
import time
import xml.etree.ElementTree as ET
import zipfile

from colors import color_label

DENSITY = {"PLA": 1.24, "PLA+": 1.24, "PETG": 1.27, "ABS": 1.04, "ASA": 1.07, "TPU": 1.21, "PA": 1.14,
           "PC": 1.20, "PVA": 1.23, "HIPS": 1.04}
LETTERS = "ABCDEFGH"


def log(*a):
    print("[Drucker]", *a, flush=True)


def tls_context():
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE      # Drucker nutzen selbstsignierte Zertifikate
    return ctx


def grams_from_mm(mm, spool):
    try:
        d = float(spool.get("density") or 0)        # aus der Open Filament Database, falls verknüpft
    except (TypeError, ValueError):
        d = 0
    d = d if 0.5 < d < 3 else DENSITY.get(str(spool.get("material", "")).upper(), 1.24)
    try:
        dia = float(str(spool.get("diameter", "1.75")).replace(",", "."))
    except ValueError:
        dia = 1.75
    r_cm = dia / 20
    return mm / 10 * math.pi * r_cm * r_cm * d


def hex_color(v):
    h = str(v or "").lstrip("#")
    return "#" + h[:6].lower() if re.match(r"^[0-9a-fA-F]{6}", h) else ""


# =====================================================================
# Minimaler MQTT-3.1.1-Client (nur QoS 0) über TLS
# =====================================================================
class MiniMQTT:
    def __init__(self, host, port, user, password, client_id, timeout=10):
        raw = socket.create_connection((host, port), timeout=timeout)
        self.sock = tls_context().wrap_socket(raw, server_hostname=host)
        self.sock.settimeout(timeout)
        self.buf = b""
        payload = self._str(client_id) + self._str(user) + self._str(password)
        var = self._str("MQTT") + bytes([4, 0xC2]) + struct.pack(">H", 60)   # user+pass+clean
        self._send(0x10, var + payload)
        ptype, body = self.read_packet()
        if ptype != 0x20 or len(body) < 2 or body[1] != 0:
            code = body[1] if len(body) > 1 else -1
            raise ConnectionError("MQTT-Anmeldung abgelehnt (Zugangscode prüfen)" if code in (4, 5) else f"MQTT CONNACK {code}")
        self.pid = 1

    @staticmethod
    def _str(s):
        b = s.encode() if isinstance(s, str) else s
        return struct.pack(">H", len(b)) + b

    @staticmethod
    def _len(n):
        out = b""
        while True:
            d, n = n % 128, n // 128
            out += bytes([d | (0x80 if n else 0)])
            if not n:
                return out

    def _send(self, first, body):
        self.sock.sendall(bytes([first]) + self._len(len(body)) + body)

    def _recv(self, n):
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise ConnectionError("Verbindung geschlossen")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def read_packet(self):
        first = self._recv(1)[0]
        mult, length = 1, 0
        while True:
            b = self._recv(1)[0]
            length += (b & 127) * mult
            mult *= 128
            if not b & 128:
                break
        return first & 0xF0, self._recv(length)

    def subscribe(self, topic):
        self.pid = self.pid % 65535 + 1
        self._send(0x82, struct.pack(">H", self.pid) + self._str(topic) + b"\x00")

    def publish(self, topic, payload):
        self._send(0x30, self._str(topic) + (payload.encode() if isinstance(payload, str) else payload))

    def ping(self):
        self._send(0xC0, b"")

    def close(self):
        try:
            self._send(0xE0, b"")
            self.sock.close()
        except OSError:
            pass


# =====================================================================
# Minimaler WebSocket-Client (Text-Frames)
# =====================================================================
class MiniWS:
    def __init__(self, host, port, path="/", protocol=None, timeout=10):
        self.sock = socket.create_connection((host, port), timeout=timeout)
        key = base64.b64encode(os.urandom(16)).decode()
        req = (f"GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
               f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n")
        if protocol:
            req += f"Sec-WebSocket-Protocol: {protocol}\r\n"
        self.sock.sendall((req + "\r\n").encode())
        self.buf = b""
        while b"\r\n\r\n" not in self.buf:
            chunk = self.sock.recv(4096)
            if not chunk:
                raise ConnectionError("WebSocket-Handshake fehlgeschlagen")
            self.buf += chunk
        head, self.buf = self.buf.split(b"\r\n\r\n", 1)
        if b" 101" not in head.split(b"\r\n")[0]:
            raise ConnectionError("WebSocket abgelehnt: " + head.split(b"\r\n")[0].decode(errors="replace"))

    def _recv(self, n):
        while len(self.buf) < n:
            chunk = self.sock.recv(65536)
            if not chunk:
                raise ConnectionError("Verbindung geschlossen")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def send(self, text, opcode=1):
        data = text.encode() if isinstance(text, str) else text
        head = bytes([0x80 | opcode])
        n = len(data)
        if n < 126:
            head += bytes([0x80 | n])
        elif n < 65536:
            head += bytes([0x80 | 126]) + struct.pack(">H", n)
        else:
            head += bytes([0x80 | 127]) + struct.pack(">Q", n)
        mask = os.urandom(4)
        self.sock.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def recv(self):
        """Liefert den nächsten Text (Ping/Pong werden intern behandelt)."""
        parts = b""
        while True:
            b1, b2 = self._recv(2)
            op, n = b1 & 0x0F, b2 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._recv(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._recv(8))[0]
            mask = self._recv(4) if b2 & 0x80 else None
            data = self._recv(n)
            if mask:
                data = bytes(b ^ mask[i % 4] for i, b in enumerate(data))
            if op == 8:
                raise ConnectionError("WebSocket geschlossen")
            if op == 9:
                self.send(data, 10)
                continue
            if op == 10:
                continue
            parts += data
            if b1 & 0x80:
                return parts.decode("utf-8", errors="replace")

    def close(self):
        try:
            self.sock.close()
        except OSError:
            pass


# =====================================================================
# FTPS mit implizitem TLS (Bambu, Port 990)
# =====================================================================
class ImplicitFTPS(ftplib.FTP_TLS):
    def __init__(self, *a, **kw):
        super().__init__(*a, context=tls_context(), **kw)
        self._sock = None

    @property
    def sock(self):
        return self._sock

    @sock.setter
    def sock(self, value):
        if value is not None and not isinstance(value, ssl.SSLSocket):
            value = self.context.wrap_socket(value, server_hostname=self.host)
        self._sock = value

    def ntransfercmd(self, cmd, rest=None):
        conn, size = ftplib.FTP.ntransfercmd(self, cmd, rest)
        if self._prot_p:
            conn = self.context.wrap_socket(conn, server_hostname=self.host, session=self.sock.session)
        return conn, size

    def fetch(self, path, limit=300 * 1024 * 1024):
        conn = self.transfercmd("RETR " + path)
        data = bytearray()
        try:
            while True:
                chunk = conn.recv(65536)
                if not chunk:
                    break
                data += chunk
                if len(data) > limit:
                    raise IOError("Datei zu groß")
        finally:
            conn.close()          # kein unwrap(): Bambu hängt sonst
        try:
            self.voidresp()
        except (ftplib.Error, OSError):
            pass
        return bytes(data)


def _ftp_recent_3mf(ftp, since, limit=4):
    """Die neuesten .3mf-Dateien auf dem Drucker (falls der Dateiname nicht zum Druckauftrag passt)."""
    found = []
    for d in ("/", "/cache", "/model", "/sdcard", "/sdcard/cache"):
        try:
            entries = list(ftp.mlsd(d, facts=["type", "modify", "size"]))
        except (ftplib.Error, OSError):
            entries = []
            try:
                names = ftp.nlst(d)
            except (ftplib.Error, OSError):
                continue
            for n in names:
                base = n.rsplit("/", 1)[-1]
                if not base.lower().endswith(".3mf"):
                    continue
                try:
                    mt = ftp.sendcmd("MDTM " + (n if n.startswith("/") else d.rstrip("/") + "/" + base)).split()[-1]
                except (ftplib.Error, OSError):
                    mt = ""
                entries.append((base, {"type": "file", "modify": mt}))
        for name, f in entries:
            if f.get("type", "file") != "file" or not name.lower().endswith(".3mf"):
                continue
            try:
                t = time.mktime(time.strptime(str(f.get("modify", ""))[:14], "%Y%m%d%H%M%S")) - time.timezone
            except ValueError:
                t = 0
            if t and t < since:
                continue
            found.append((t, d.rstrip("/") + "/" + name))
    return [p for _, p in sorted(found, reverse=True)[:limit]]


def bambu_fetch_3mf(host, code, candidates, timeout=20, since=None):
    ftp = ImplicitFTPS(timeout=timeout)
    ftp.connect(host, 990)
    ftp.login("bblp", code)
    ftp.prot_p()
    try:
        cands = list(candidates)
        if since:
            try:
                cands += [p for p in _ftp_recent_3mf(ftp, since) if p not in cands]
            except Exception:  # noqa: BLE001 – Verzeichnisliste ist nur ein Zusatz
                pass
        for p in cands:
            try:
                data = ftp.fetch(p)
                if data[:2] == b"PK":
                    return p, data
            except (ftplib.Error, OSError):
                continue
    finally:
        try:
            ftp.quit()
        except Exception:  # noqa: BLE001
            pass
    return None, None


def parse_slice_info(data, plate=None):
    """3MF → [{id, used_g, type, color}] für die gewählte Platte."""
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        try:
            xml = z.read("Metadata/slice_info.config")
        except KeyError:
            return []
    root = ET.fromstring(xml)
    plates = []
    for p in root.iter("plate"):
        idx = None
        for m in p.findall("metadata"):
            if m.get("key") == "index":
                idx = int(m.get("value") or 0)
        fils = [{"id": int(f.get("id") or 0), "used_g": float(f.get("used_g") or 0),
                 "type": f.get("type") or "", "color": hex_color(f.get("color"))} for f in p.iter("filament")]
        plates.append((idx, fils))
    if not plates:
        return []
    if plate is not None:
        for idx, fils in plates:
            if idx == plate:
                return fils
    with_use = [f for _, f in plates if any(x["used_g"] > 0 for x in f)]
    return with_use[0] if with_use else plates[0][1]


def color_dist(a, b):
    try:
        ca = [int(a[i:i + 2], 16) for i in (1, 3, 5)]
        cb = [int(b[i:i + 2], 16) for i in (1, 3, 5)]
        return sum((x - y) ** 2 for x, y in zip(ca, cb)) ** 0.5
    except (ValueError, IndexError, TypeError):
        return 999


# =====================================================================
# Basisklasse
# =====================================================================
class Connector(threading.Thread):
    def __init__(self, cfg, hub):
        super().__init__(daemon=True, name=f"drucker-{cfg['id']}")
        self.cfg, self.hub = cfg, hub
        self.stop_ev = threading.Event()
        self.status = {"connected": False, "state": "", "progress": None, "job": "", "error": "", "slots": [],
                       "active": [], "note": ""}

    def stop(self):
        self.stop_ev.set()

    def run(self):
        backoff = 3
        while not self.stop_ev.is_set():
            try:
                self.session()
                backoff = 3
            except Exception as e:  # noqa: BLE001
                self.status["connected"] = False
                self.status["error"] = str(e)[:200]
                log(self.cfg.get("name"), "getrennt:", e)
            self.stop_ev.wait(backoff)
            backoff = min(backoff * 2, 60)

    def session(self):
        raise NotImplementedError


# =====================================================================
# Bambu Lab
# =====================================================================
def bambu_slot_key(ams_id, tray_id):
    ams_id, tray_id = int(ams_id), int(tray_id)
    if ams_id in (254, 255):
        return "ext" if ams_id == 254 else "ext2"
    return f"{ams_id}:{tray_id}"


def bambu_slot_label(key):
    if key == "ext":
        return "Extern"
    if key == "ext2":
        return "Extern 2"
    a, t = (int(x) for x in key.split(":"))
    if a in (254, 255):
        return "Extern"
    if a >= 128:
        return f"HT{a - 127}"
    return f"{LETTERS[a % 8]}{t + 1}"


def bambu_global_to_key(v):
    try:
        v = int(v)
    except (TypeError, ValueError):
        return None
    if v < 0 or v == 65535:
        return None
    if v in (254, 255):
        return "ext" if v == 254 else "ext2"
    if v >= 256:                      # Dual-Nozzle-Kodierung (ams<<8 | slot)
        a, t = v >> 8, v & 0xFF
        return "ext" if a in (254, 255) else f"{a}:{t}"
    if v >= 128:
        return f"{v}:0"
    return f"{v // 4}:{v % 4}"


class BambuConnector(Connector):
    kind = "bambu"

    def __init__(self, cfg, hub):
        super().__init__(cfg, hub)
        self.data = {}
        self.job = None
        self.pending_cmd = None     # zuletzt gesehener Druckbefehl (project_file) vom Slicer
        self.pushall_ok = True

    # ---------- Zustand ----------
    def merge(self, rep):
        p = rep.get("print")
        if isinstance(p, dict):
            cur = self.data.setdefault("print", {})
            for k, v in p.items():
                if isinstance(v, dict) and isinstance(cur.get(k), dict) and k != "ams":
                    cur[k].update(v)
                else:
                    cur[k] = v

    def trays(self):
        p = self.data.get("print", {})
        out = []
        ams = p.get("ams") if isinstance(p.get("ams"), dict) else {}
        for unit in ams.get("ams") or []:
            for t in unit.get("tray") or []:
                try:
                    key = bambu_slot_key(unit.get("id", 0), t.get("id", 0))
                except (TypeError, ValueError):
                    continue
                out.append(self._tray(key, t))
        vts = []
        if isinstance(p.get("vt_tray"), dict):
            vts.append(p["vt_tray"])
        if isinstance(p.get("vir_slot"), list):
            vts.extend(x for x in p["vir_slot"] if isinstance(x, dict))
        seen = set()
        for t in vts:
            key = bambu_global_to_key(t.get("id", 254)) or "ext"
            if key in seen:
                continue
            seen.add(key)
            out.append(self._tray(key, t))
        return out

    @staticmethod
    def _tray(key, t):
        uuid = str(t.get("tray_uuid") or "").strip("0") and str(t.get("tray_uuid"))
        try:
            remain = int(t.get("remain", -1))
        except (TypeError, ValueError):
            remain = -1
        return {"key": key, "label": bambu_slot_label(key), "type": t.get("tray_type") or "",
                "color": hex_color(t.get("tray_color")), "remain": remain if remain >= 0 else None,
                "tag": uuid or "", "brand": t.get("tray_sub_brands") or "", "loaded": bool(t.get("tray_type"))}

    def active_keys(self):
        p = self.data.get("print", {})
        keys = set()
        ams = p.get("ams") if isinstance(p.get("ams"), dict) else {}
        tn = str(ams.get("tray_now", ""))
        k = None if tn in ("255", "") else bambu_global_to_key(tn)      # 255 = kein Filament geladen
        if k:
            keys.add(k)
        try:   # Dual-Nozzle: aktiver Slot je Extruder
            for e in p.get("device", {}).get("extruder", {}).get("info", []):
                k2 = bambu_global_to_key(e.get("snow"))
                if k2:
                    keys.add(k2)
        except AttributeError:
            pass
        return keys

    # ---------- Verbindung ----------
    def session(self):
        c = self.cfg
        if not (c.get("host") and c.get("serial") and c.get("code")):
            raise ConnectionError("IP, Seriennummer und Zugangscode eintragen")
        sn = c["serial"].strip().upper()
        cli = MiniMQTT(c["host"], 8883, "bblp", c["code"], f"filamentor-{os.urandom(3).hex()}")
        self.status.update(connected=True, error="")
        log(c.get("name"), "MQTT verbunden")
        cli.subscribe(f"device/{sn}/report")
        cli.subscribe(f"device/{sn}/request")          # Druckbefehle des Slicers (AMS-Zuordnung)
        if self.pushall_ok:
            cli.publish(f"device/{sn}/request", json.dumps({"pushing": {"sequence_id": "0", "command": "pushall"}}))
        started, last_ping = time.time(), time.time()
        cli.sock.settimeout(5)
        try:
            while not self.stop_ev.is_set():
                if time.time() - last_ping > 30:
                    cli.ping()
                    last_ping = time.time()
                try:
                    ptype, body = cli.read_packet()
                except (socket.timeout, TimeoutError):
                    continue
                except ConnectionError:
                    if time.time() - started < 5 and self.pushall_ok:
                        self.pushall_ok = False   # Drucker ohne Entwicklermodus lehnt Befehle ab
                        log(c.get("name"), "pushall abgelehnt – lese nur noch Status")
                    raise
                if ptype != 0x30:
                    continue
                tl = struct.unpack(">H", body[:2])[0]
                topic, payload = body[2:2 + tl].decode(errors="replace"), body[2 + tl:]
                try:
                    msg = json.loads(payload)
                except (json.JSONDecodeError, UnicodeDecodeError):
                    continue
                if topic.endswith("/request"):
                    self.on_request(msg)
                else:
                    self.merge(msg)
                    self.on_update()
        finally:
            cli.close()
            self.status["connected"] = False

    def on_request(self, msg):
        p = msg.get("print") if isinstance(msg, dict) else None
        if isinstance(p, dict) and p.get("command") == "project_file":
            self.pending_cmd = {"ams_mapping": p.get("ams_mapping"), "param": p.get("param") or "",
                                "url": p.get("url") or "", "subtask": p.get("subtask_name") or "", "t": time.time()}
            log(self.cfg.get("name"), "Druckbefehl erkannt:", self.pending_cmd["subtask"], self.pending_cmd["ams_mapping"])

    def on_update(self):
        p = self.data.get("print", {})
        state = str(p.get("gcode_state") or "")
        trays = self.trays()
        self.status.update(state=state, progress=p.get("mc_percent"), job=p.get("subtask_name") or "",
                           slots=trays, active=sorted(self.active_keys()))
        self.hub.auto_assign(self.cfg["id"], trays)
        job_id = str(p.get("subtask_id") or p.get("task_id") or "") + "|" + str(p.get("subtask_name") or p.get("gcode_file") or "")
        running = state in ("PREPARE", "RUNNING", "PAUSE", "SLICING")
        if running and (self.job is None or self.job["id"] != job_id):
            if self.job:
                self.finish_job("FAILED")
            self.start_job(job_id, p, trays)
        if self.job:
            self.job["used_keys"] |= self.active_keys()
            if isinstance(p.get("mapping"), list) and p["mapping"]:
                self.job["mapping"] = p["mapping"]
            if p.get("mc_percent") is not None:
                self.job["progress"] = p.get("mc_percent")
            for t in trays:
                if t["remain"] is not None:
                    self.job["remain_end"][t["key"]] = t["remain"]
            if state in ("FINISH", "FAILED") or (state == "IDLE" and self.job.get("seen_running")):
                self.finish_job(state)
            elif state == "RUNNING":
                self.job["seen_running"] = True

    def start_job(self, job_id, p, trays):
        cmd = self.pending_cmd if self.pending_cmd and time.time() - self.pending_cmd["t"] < 900 else None
        self.pending_cmd = None
        self.job = {"id": job_id, "name": p.get("subtask_name") or "Druck", "start": time.time(),
                    "gcode_file": p.get("gcode_file") or "", "cmd": cmd, "mapping": p.get("mapping"),
                    "used_keys": set(), "progress": p.get("mc_percent") or 0, "filaments": None,
                    "remain_start": {t["key"]: t["remain"] for t in trays if t["remain"] is not None},
                    "remain_end": {}, "assign": dict(self.hub.assignments(self.cfg["id"])), "ftp_error": ""}
        log(self.cfg.get("name"), "Druck gestartet:", self.job["name"])
        threading.Thread(target=self.load_3mf, args=(self.job,), daemon=True).start()

    def load_3mf(self, job):
        c = self.cfg
        cands = []
        for src in ((job.get("cmd") or {}).get("url", ""), job.get("gcode_file", "")):
            m = re.sub(r"^(ftp|file)://[^/]*", "", src or "")
            if m and m.lower().endswith(".3mf"):
                cands.append(m if m.startswith("/") else "/" + m)
        name = job["name"]
        for d in ("/", "/cache/", "/sdcard/", "/model/", "/sdcard/cache/"):
            for ext in (".gcode.3mf", ".3mf"):
                cands.append(d + name + ("" if name.lower().endswith(".3mf") else ext))
        cands = list(dict.fromkeys(cands))
        plate = None
        m = re.search(r"plate_(\d+)", ((job.get("cmd") or {}).get("param") or "") + " " + job.get("gcode_file", ""))
        if m:
            plate = int(m.group(1))
        url = (job.get("cmd") or {}).get("url", "")
        if url.lower().startswith(("http://", "https://")):     # Druck aus Bambu Handy / MakerWorld: 3MF aus der Cloud
            try:
                with urllib.request.urlopen(url, timeout=30, context=ssl.create_default_context()) as r:
                    data = r.read(300 * 1024 * 1024)
                if data[:2] == b"PK":
                    job["filaments"] = parse_slice_info(data, plate)
                    log(c.get("name"), "3MF aus der Cloud gelesen:", job["filaments"])
                    return
            except Exception as e:  # noqa: BLE001
                log(c.get("name"), "3MF-Download fehlgeschlagen:", e)
        for attempt in range(3):
            try:
                path, data = bambu_fetch_3mf(c["host"], c["code"], cands, since=job["start"] - 6 * 3600)
                if data:
                    job["filaments"] = parse_slice_info(data, plate)
                    log(c.get("name"), "3MF gelesen:", path, job["filaments"])
                    return
                job["ftp_error"] = "Druckdatei auf dem Drucker nicht gefunden"
            except Exception as e:  # noqa: BLE001
                job["ftp_error"] = f"FTP: {e}"[:200]
            time.sleep(10 * (attempt + 1))
        log(c.get("name"), "3MF nicht verfügbar:", job["ftp_error"])

    def map_filament(self, job, idx, fil, trays):
        """Filament-Nummer aus der 3MF → Slot-Schlüssel."""
        for src in ((job.get("cmd") or {}).get("ams_mapping"), job.get("mapping")):
            if isinstance(src, list) and 0 <= idx - 1 < len(src):
                k = bambu_global_to_key(src[idx - 1])
                if k:
                    return k, "Zuordnung vom Slicer"
        used = [f for f in job["filaments"] if f["used_g"] > 0]
        if len(used) == 1 and len(job["used_keys"]) == 1:
            return next(iter(job["used_keys"])), "aktiver Slot"
        cand = [t for t in trays if t["loaded"] and (not fil["type"] or t["type"].upper() == fil["type"].upper())]
        if job["used_keys"]:
            cand = [t for t in cand if t["key"] in job["used_keys"]] or cand
        if cand:
            best = min(cand, key=lambda t: color_dist(t["color"], fil["color"]))
            return best["key"], "Farbe/Material"
        return None, ""

    def finish_job(self, state):
        job, self.job = self.job, None
        if not job:
            return
        for _ in range(30):          # kurz auf laufenden 3MF-Download warten
            if job["filaments"] is not None or job["ftp_error"]:
                break
            time.sleep(1)
        ok = state == "FINISH"
        factor = 1.0 if ok else max(0.0, min(1.0, float(job.get("progress") or 0) / 100))
        trays = self.status.get("slots") or []
        usage, weigh, notes = {}, set(), []
        method = ""
        if job["filaments"]:
            method = "3MF" + ("" if ok else f" × {round(factor * 100)} %")
            for f in job["filaments"]:
                if f["used_g"] <= 0:
                    continue
                key, how = self.map_filament(job, f["id"], f, trays)
                if key:
                    usage[key] = usage.get(key, 0) + f["used_g"] * factor
                else:
                    notes.append(f"Filament {f['id']} ({f['type']}) ohne Slot")
        else:
            if job["ftp_error"]:
                notes.append(job["ftp_error"])
            for key in job["used_keys"] or set():
                a, b = job["remain_start"].get(key), job["remain_end"].get(key)
                sid = job["assign"].get(key) or self.hub.assignments(self.cfg["id"]).get(key)
                s = self.hub.store.get_spool(sid) if sid else None
                if a is not None and b is not None and a > b and s:
                    usage[key] = (a - b) / 100 * float(s.get("net") or 1000)
                    method = "AMS-Rest-%"
                else:
                    weigh.add(key)
            if weigh:
                method = method + (" + " if method else "") + "bitte wiegen"
        self.hub.record_job(self.cfg, job["name"], state, job["start"], usage, weigh, method, notes, job["assign"])


# =====================================================================
# Creality K2 mit CFS
# =====================================================================
# Interne Gerätekennungen von Creality → Verkaufsname
CREALITY_MODELS = {"F008": "K2 Plus", "CR-K1": "K1", "CR-K1 Max": "K1 Max", "K1C": "K1C", "K1 SE": "K1 SE"}

SLICER_TAIL = re.compile(r"_(?:[A-Za-z][A-Za-z0-9+\-]*_)?(\d+)h(\d+)m(\d+)s$")


def pretty_job(fname):
    """Lesbarer Druckname: 'Bowser-Cube.007.stl_PLA_11h27m43s.gcode' -> ('Bowser-Cube', 41263 s Schätzung)."""
    n = os.path.basename(str(fname or ""))
    est = None
    n = re.sub(r"\.(gcode|bgcode|gco|3mf)$", "", n, flags=re.I)
    n = re.sub(r"\.gcode$", "", n, flags=re.I)                    # .gcode.3mf
    m = SLICER_TAIL.search(n)
    if m:
        est = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
        n = n[:m.start()]
    n = re.sub(r"\.(stl|3mf|obj|step|stp|amf)$", "", n, flags=re.I)
    n = re.sub(r"\.\d{3}$", "", n)                                 # Blender-Kopien wie .007
    n = n.replace("_", " ").strip()
    return n or "Druck", est


def creality_color(v):
    h = str(v or "").lstrip("#")
    if len(h) == 7 and h[0] == "0":      # CFS meldet teils "#0RRGGBB"
        h = h[1:]
    return hex_color(h)


def creality_slot_key(box, slot_id, box_type):
    return "ext" if box_type == 1 else f"{box}:{slot_id}"


def creality_slot_label(key):
    if key == "ext":
        return "Spulenhalter"
    b, s = key.split(":")
    return f"CFS{b} {LETTERS[int(s) % 8]}"


class CrealityConnector(Connector):
    kind = "creality"
    FLUSH_G = 10

    def __init__(self, cfg, hub):
        super().__init__(cfg, hub)
        self.data = {}
        self.job = None
        self.last_len = None
        self.done_sig = None

    def slots(self):
        out, active = [], None
        boxes = (self.data.get("boxsInfo") or {}).get("materialBoxs") or []
        for b in boxes:
            btype = b.get("type", 0)
            for m in b.get("materials") or []:
                if m.get("id") is None:
                    continue
                key = creality_slot_key(b.get("id", 0), int(m.get("id")), btype)
                try:
                    pct = int(m.get("percent"))
                except (TypeError, ValueError):
                    pct = None
                out.append({"key": key, "label": creality_slot_label(key), "type": m.get("type") or "",
                            "color": creality_color(m.get("color")),
                            "remain": pct, "tag": str(m.get("rfid") or ""), "brand": m.get("vendor") or m.get("name") or "",
                            "loaded": bool(m.get("type"))})
                if m.get("selected"):
                    active = key
        if not any(x["key"] == "ext" for x in out):
            # Ohne CFS (z. B. K1 mit Spulenhalter) und als Ausweich-Slot: der externe Spulenhalter
            out.append({"key": "ext", "label": creality_slot_label("ext"), "type": "", "color": "", "remain": None,
                        "tag": "", "brand": "", "loaded": True})
        return out, active

    def session(self):
        c = self.cfg
        if not c.get("host"):
            raise ConnectionError("IP-Adresse eintragen")
        ws = MiniWS(c["host"], 9999, "/", "wsslicer")
        self.status.update(connected=True, error="")
        log(c.get("name"), "WebSocket verbunden")
        ws.sock.settimeout(2)
        last_poll, last_rx, last_flush = 0.0, time.time(), time.time()
        try:
            while not self.stop_ev.is_set():
                now = time.time()
                if now - last_poll > 5:
                    ws.send(json.dumps({"method": "get", "params": {"boxsInfo": 1}}, separators=(",", ":")))
                    ws.send(json.dumps({"method": "get", "params": {"ReqPrinterPara": 1}}, separators=(",", ":")))
                    last_poll = now
                if now - last_rx > 40:
                    raise ConnectionError("keine Daten vom Drucker")
                if self.job and now - last_flush > 120:
                    self.flush(False)
                    last_flush = now
                try:
                    text = ws.recv()
                except (socket.timeout, TimeoutError):
                    continue
                last_rx = time.time()
                if text == "ok":
                    continue
                try:
                    msg = json.loads(text)
                except json.JSONDecodeError:
                    continue
                if not isinstance(msg, dict):
                    continue
                if msg.get("ModeCode") == "heart_beat":
                    ws.send("ok")
                    continue
                self.data.update(msg)
                self.on_update()
        finally:
            ws.close()
            self.status["connected"] = False

    def on_update(self):
        d = self.data
        slots, active = self.slots()
        state = d.get("state")
        prog = d.get("printProgress", d.get("dProgress"))
        fname = str(d.get("printFileName") or "")
        model = str(d.get("model") or "").strip()
        model = CREALITY_MODELS.get(model, model.replace("CR-", ""))
        name, est = pretty_job(fname)
        left = None
        try:
            left = int(d.get("printLeftTime"))                     # Restzeit vom Drucker in Sekunden
        except (TypeError, ValueError):
            pass
        if (left is None or left <= 0) and est and prog is not None:
            try:
                left = int(est * (1 - float(prog) / 100))         # sonst aus der Slicer-Schätzung im Dateinamen
            except (TypeError, ValueError):
                left = None
        self.status.update(state={0: "IDLE", 1: "RUNNING", 2: "FINISH", 4: "FAILED", 5: "PAUSE"}.get(state, str(state or "")),
                           progress=prog, job=name if fname else "", left=left if state in (1, 5) else None, slots=slots,
                           active=[active or "ext"] if state == 1 else ([active] if active else []), note=model)
        self.hub.auto_assign(self.cfg["id"], slots)
        try:
            length = float(d.get("usedMaterialLength"))
        except (TypeError, ValueError):
            length = None
        if length is not None:
            new_job = self.job is None or (fname and fname != self.job["file"]) or (self.last_len is not None and length < self.last_len - 5)
            already_done = self.done_sig and self.done_sig[0] == fname and length >= self.done_sig[1] - 5
            if new_job and state == 1 and not already_done:
                if self.job:
                    self.finish("unterbrochen")
                self.job = {"file": fname, "name": pretty_job(fname)[0], "start": time.time(),
                            "mm": {}, "booked_g": {}, "assign": dict(self.hub.assignments(self.cfg["id"])), "done": False,
                            "joined": length >= 5}
                # Lief der Druck schon, zählt der Verbrauch ab jetzt (frühere Slots sind unbekannt)
                self.last_len = length
                self.done_sig = None
                log(self.cfg.get("name"), "Druck erkannt:", self.job["name"])
            if self.job and self.last_len is not None and length > self.last_len:
                key = active or "ext"
                self.job["mm"][key] = self.job["mm"].get(key, 0) + (length - self.last_len)
            self.last_len = length
        if self.job and state in (2, 4):
            self.job["done"] = state == 2
            self.done_sig = (fname, length or 0)
            self.finish("Fertig" if state == 2 else "Abgebrochen")
            self.last_len = None

    def flush(self, final):
        """Bucht aufgelaufene Gramm zwischendurch (ab FLUSH_G) bzw. am Ende alles."""
        job = self.job
        if not job:
            return {}
        out = {}
        for key, mm in job["mm"].items():
            sid = job["assign"].get(key) or self.hub.assignments(self.cfg["id"]).get(key)
            s = self.hub.store.get_spool(sid) if sid else None
            g_total = grams_from_mm(mm, s or {})
            g_new = g_total - job["booked_g"].get(key, 0)
            if final or g_new >= self.FLUSH_G:
                out[key] = g_new
                job["booked_g"][key] = g_total
        if out:
            self.hub.deduct(self.cfg, job, out)
        return out

    def finish(self, state):
        job = self.job
        if not job:
            return
        self.flush(True)
        usage = {}
        for key, mm in job["mm"].items():
            sid = job["assign"].get(key) or self.hub.assignments(self.cfg["id"]).get(key)
            s = self.hub.store.get_spool(sid) if sid else None
            usage[key] = grams_from_mm(mm, s or {})
        self.job = None
        notes = ["Filamentor kam erst während des Drucks dazu – Verbrauch ab da gezählt"] if job.get("joined") else []
        self.hub.record_job(self.cfg, job["name"], state, job["start"], usage, set(), "Länge × Dichte", notes,
                            job["assign"], already_booked=True)




# =====================================================================
# Snapmaker U1 (Klipper + Moonraker, vier Werkzeugköpfe)
# =====================================================================
MOONRAKER_STATE = {"standby": "IDLE", "printing": "RUNNING", "paused": "PAUSE", "complete": "FINISH",
                   "cancelled": "FAILED", "error": "FAILED"}


def extruder_key(name):
    """'extruder' -> 'e0', 'extruder1' -> 'e1' …"""
    m = re.match(r"^extruder(\d*)$", str(name or ""))
    return f"e{int(m.group(1) or 0)}" if m else None


class SnapmakerConnector(Connector):
    kind = "snapmaker"
    FLUSH_G = 10
    POLL_S = 3

    def __init__(self, cfg, hub):
        super().__init__(cfg, hub)
        self.base = None
        self.extruders = []
        self.job = None
        self.last_fu = None
        self.done_file = None

    # ---- HTTP ----
    def get(self, path, timeout=8):
        req = urllib.request.Request(self.base + path, headers={"Accept": "application/json"})
        if self.cfg.get("code"):
            req.add_header("X-Api-Key", self.cfg["code"])
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:   # noqa: S310 – Adresse aus der Druckerkonfiguration
                return json.loads(r.read(2_000_000) or b"{}").get("result") or {}
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                raise ConnectionError("Moonraker verlangt einen API-Schlüssel")
            raise

    def find_base(self):
        host = self.cfg.get("host", "")
        cands = [f"http://{host}"] if ":" in host else [f"http://{host}:7125", f"http://{host}"]
        last = None
        for b in cands:
            self.base = b
            try:
                self.get("/server/info", timeout=4)
                return
            except ConnectionError:
                raise
            except Exception as e:  # noqa: BLE001
                last = e
        raise ConnectionError(f"Moonraker nicht erreichbar ({last})")

    # ---- Ablauf ----
    def session(self):
        if not self.cfg.get("host"):
            raise ConnectionError("IP-Adresse eintragen")
        self.find_base()
        objs = self.get("/printer/objects/list").get("objects") or []
        self.extruders = sorted((o for o in objs if extruder_key(o)), key=lambda o: int(extruder_key(o)[1:])) or ["extruder"]
        extra = [o for o in ("filament_detect", "print_task_config") if o in objs]
        # Filamentsensoren je Kopf (z. B. „filament_motion_sensor e0_filament“): zeigen, ob überhaupt Filament geladen ist
        self.sensors = {}
        for o in objs:
            m = re.match(r"^filament_(?:motion|switch)_sensor\s+e(\d)_filament$", o)
            if m:
                self.sensors["e" + m.group(1)] = o
        self.status.update(connected=True, error="")
        log(self.cfg.get("name"), "Moonraker verbunden:", self.base, f"{len(self.extruders)} Köpfe",
            "Objekte:", ", ".join(extra + sorted(self.sensors.values())) or "keine Filamentdaten")
        q = "&".join(["print_stats", "toolhead", "virtual_sdcard"] + extra + [urllib.parse.quote(o) for o in self.sensors.values()])
        last_flush = time.time()
        try:
            while not self.stop_ev.is_set():
                st = self.get("/printer/objects/query?" + q).get("status") or {}
                self.raw = {k: st.get(k) for k in extra + list(self.sensors.values())}
                self.on_status(st)
                if self.job and time.time() - last_flush > 120:
                    self.flush(False)
                    last_flush = time.time()
                self.stop_ev.wait(self.POLL_S)
        finally:
            self.status["connected"] = False

    def slots(self, st):
        """Filament je Kopf: zuerst RFID (filament_detect), sonst das am Drucker/im Slicer eingestellte Filament
        (print_task_config). Ein Filamentsensor, der „leer“ meldet, hat Vorrang."""
        info = ((st.get("filament_detect") or {}).get("info")) or []
        ptc = st.get("print_task_config") or {}

        def at(name, i):
            v = ptc.get(name)
            return v[i] if isinstance(v, list) and i < len(v) else None

        def val(x):
            x = str(x if x is not None else "").strip()
            return "" if x.upper() in ("NONE", "NULL", "-", "UNKNOWN") else x

        out = []
        for i, ex in enumerate(self.extruders):
            key = extruder_key(ex)
            f = info[i] if i < len(info) and isinstance(info[i], dict) else {}
            uid = f.get("CARD_UID")
            has_card = isinstance(uid, list) and any(int(b or 0) for b in uid)
            vendor = val(f.get("VENDOR"))
            typ = " ".join(x for x in (val(f.get("MAIN_TYPE")), val(f.get("SUB_TYPE"))) if x)
            color = ""
            rgb = f.get("RGB_1")
            if isinstance(rgb, (int, float)) and (vendor or has_card or typ):
                color = f"#{int(rgb) & 0xFFFFFF:06x}"
            tag = "".join(f"{int(b) & 0xFF:02X}" for b in uid) if has_card else ""
            if not typ:                       # kein RFID: eingestelltes Filament verwenden
                typ = " ".join(x for x in (val(at("filament_type", i)), val(at("filament_sub_type", i))) if x)
                vendor = vendor or val(at("filament_vendor", i))
                c = val(at("filament_color_rgba", i)) or val(at("filament_color", i))
                m = re.match(r"^#?([0-9A-Fa-f]{6})", c)
                if m and not color:
                    color = "#" + m.group(1).lower()
            sensor = st.get(self.sensors.get(key, "")) if getattr(self, "sensors", None) else None
            present = sensor.get("filament_detected") if isinstance(sensor, dict) else None
            if present is False:
                typ, vendor, color, tag = "", "", "", ""
            out.append({"key": key, "label": f"Kopf {i + 1}", "type": typ, "color": color, "remain": None,
                        "tag": tag, "brand": vendor, "loaded": bool(present) if present is not None else bool(vendor or typ)})
        return out

    def on_status(self, st):
        ps = st.get("print_stats") or {}
        state = str(ps.get("state") or "")
        fname = str(ps.get("filename") or "")
        active = extruder_key((st.get("toolhead") or {}).get("extruder")) or "e0"
        try:
            prog = round(float((st.get("virtual_sdcard") or {}).get("progress") or 0) * 100, 1)
        except (TypeError, ValueError):
            prog = None
        slots = self.slots(st)
        running = state in ("printing", "paused")
        self.status.update(state=MOONRAKER_STATE.get(state, state), progress=prog if running else None,
                           job=pretty_job(fname)[0] if fname else "", slots=slots, active=[active] if state == "printing" else [])
        self.hub.auto_assign(self.cfg["id"], [s for s in slots if s["tag"]])
        try:
            fu = float(ps.get("filament_used") or 0)
        except (TypeError, ValueError):
            fu = 0.0
        if state == "printing" and (self.job is None or fname != self.job["file"]) and fname != self.done_file:
            if self.job:
                self.finish("unterbrochen", False)
            self.job = {"file": fname, "name": pretty_job(fname)[0], "start": time.time(), "mm": {},
                        "booked_g": {}, "assign": dict(self.hub.assignments(self.cfg["id"])), "joined": fu >= 5}
            self.last_fu = fu
            log(self.cfg.get("name"), "Druck erkannt:", self.job["name"])
        if self.job and self.last_fu is not None and fu > self.last_fu and state in ("printing", "paused"):
            self.job["mm"][active] = self.job["mm"].get(active, 0) + (fu - self.last_fu)
        if self.job:
            self.last_fu = fu
        if self.job and state in ("complete", "cancelled", "error"):
            self.done_file = fname
            self.finish("Fertig" if state == "complete" else "Abgebrochen", state == "complete")
        if state in ("standby",):
            self.done_file = None

    def grams(self, key, mm):
        sid = self.job["assign"].get(key) or self.hub.assignments(self.cfg["id"]).get(key)
        s = self.hub.store.get_spool(sid) if sid else None
        return grams_from_mm(mm, s or {})

    def flush(self, final, exact=None):
        job = self.job
        if not job:
            return {}
        out = {}
        keys = set(job["mm"]) | set(exact or {})
        for key in keys:
            g_total = (exact or {}).get(key, self.grams(key, job["mm"].get(key, 0)) if exact is None else 0)
            g_new = g_total - job["booked_g"].get(key, 0)
            if final or g_new >= self.FLUSH_G:
                out[key] = g_new
                job["booked_g"][key] = g_total
        out = {k: v for k, v in out.items() if v > 0}
        if out:
            self.hub.deduct(self.cfg, job, out)
        return out

    def exact_weights(self):
        """Gewichte pro Werkzeugkopf aus den G-Code-Metadaten – nur wenn sie zu den gemessenen Köpfen passen."""
        try:
            meta = self.get("/server/files/metadata?filename=" + urllib.parse.quote(self.job["file"]))
        except Exception:  # noqa: BLE001
            return None
        used = {k for k, mm in self.job["mm"].items() if mm > 1}
        w = meta.get("filament_weights")
        if isinstance(w, list) and w:
            ex = {f"e{i}": float(g) for i, g in enumerate(w) if isinstance(g, (int, float)) and g > 0}
            return ex if ex and set(ex) == used else None
        total = meta.get("filament_weight_total")
        if isinstance(total, (int, float)) and total > 0 and len(used) == 1:
            return {next(iter(used)): float(total)}
        return None

    def finish(self, state, complete):
        job = self.job
        if not job:
            return
        exact = self.exact_weights() if complete and not job["joined"] else None
        self.flush(True, exact)
        usage = dict(exact) if exact else {k: self.grams(k, mm) for k, mm in job["mm"].items()}
        notes = ["Filamentor kam erst während des Drucks dazu – Verbrauch ab da gezählt"] if job["joined"] else []
        self.job = None
        self.last_fu = None
        self.hub.record_job(self.cfg, job["name"], state, job["start"], usage, set(),
                            "G-Code (exakt)" if exact else "Länge × Dichte", notes, job["assign"], already_booked=True)


# =====================================================================
# Hub: verwaltet alle Drucker, Slot-Zuordnungen und Buchungen
# =====================================================================
CONNECTORS = {"bambu": BambuConnector, "creality": CrealityConnector, "snapmaker": SnapmakerConnector}


NOZZLE_MATERIALS = ("Messing", "gehärtet", "Edelstahl", "Wolframcarbid")


def default_nozzles(typ):
    """Düsen, solange am Drucker keine eingetragen sind."""
    if typ == "snapmaker":
        return [{"id": f"K{i}", "name": f"Kopf {i}", "diameter": 0.4, "material": "gehärtet"} for i in range(1, 5)]
    return [{"id": "N1", "name": "Düse", "diameter": 0.4, "material": "gehärtet" if typ == "bambu" else "Messing"}]


def clean_nozzles(raw):
    """Düsenliste aus dem Formular prüfen: höchstens 8, Durchmesser 0,1–2 mm."""
    out, seen = [], set()
    for i, n in enumerate(raw if isinstance(raw, list) else []):
        if not isinstance(n, dict):
            continue
        name = str(n.get("name") or "").strip()[:30]
        try:
            d = round(float(str(n.get("diameter") or "0.4").replace(",", ".")), 2)
        except ValueError:
            d = 0.4
        if not name or not 0.1 <= d <= 2:
            continue
        nid = re.sub(r"[^A-Za-z0-9_-]", "", str(n.get("id") or ""))[:12] or f"N{i + 1}"
        while nid in seen:
            nid += "x"
        seen.add(nid)
        mat = str(n.get("material") or "")
        out.append({"id": nid, "name": name, "diameter": d, "material": mat if mat in NOZZLE_MATERIALS else ""})
        if len(out) == 8:
            break
    return out


class Hub:
    def __init__(self, store):
        self.store = store            # Objekt mit get_spool, all_spools, put_spool, setting, set_setting, lock, now_ms
        self.conns = {}
        self.tag_cache = {}
        self.lock = threading.RLock()

    # ---------- Konfiguration ----------
    def configs(self):
        return [p for p in self.store.setting("printers", []) if isinstance(p, dict) and p.get("id")]

    def start_all(self):
        for cfg in self.configs():
            self.start(cfg)

    def start(self, cfg):
        with self.lock:
            old = self.conns.pop(cfg["id"], None)
            if old:
                old.stop()
            if cfg.get("enabled", True) and cfg.get("type") in CONNECTORS:
                c = CONNECTORS[cfg["type"]](cfg, self)
                self.conns[cfg["id"]] = c
                c.start()

    def save_config(self, cfg):
        with self.lock:
            lst = [p for p in self.configs() if p["id"] != cfg["id"]]
            old = next((p for p in self.configs() if p["id"] == cfg["id"]), {})
            if not cfg.get("code") and old.get("code"):
                cfg["code"] = old["code"]     # Zugangscode nicht erneut eingeben müssen
            if "nozzles" not in cfg and old.get("nozzles"):
                cfg["nozzles"] = old["nozzles"]
            ids = {n["id"] for n in self.nozzles(cfg)}
            sn = self.store.setting("slotNozzles", {}) or {}
            if cfg["id"] in sn:                # Slots mit gelöschter Düse zurücksetzen
                sn[cfg["id"]] = {k: v for k, v in sn[cfg["id"]].items() if v in ids}
                self.store.set_setting("slotNozzles", sn)
            lst.append(cfg)
            self.store.set_setting("printers", lst)
        self.start(cfg)

    def delete(self, pid):
        with self.lock:
            self.store.set_setting("printers", [p for p in self.configs() if p["id"] != pid])
            slots = self.store.setting("slots", {})
            slots.pop(pid, None)
            self.store.set_setting("slots", slots)
            sn = self.store.setting("slotNozzles", {}) or {}
            if sn.pop(pid, None) is not None:
                self.store.set_setting("slotNozzles", sn)
            c = self.conns.pop(pid, None)
            if c:
                c.stop()

    def debug(self):
        """Rohdaten der Filament-Objekte (Fehlersuche): /api/printers/debug"""
        with self.lock:
            conns = list(self.conns.items())
        return {pid: {"name": c.cfg.get("name"), "type": c.cfg.get("type"), "raw": getattr(c, "raw", None)} for pid, c in conns}

    def overview(self):
        out = []
        for cfg in self.configs():
            c = self.conns.get(cfg["id"])
            st = dict(c.status) if c else {"connected": False, "error": "deaktiviert" if not cfg.get("enabled", True) else ""}
            out.append({"id": cfg["id"], "name": cfg.get("name") or cfg["id"], "type": cfg.get("type"),
                        "host": cfg.get("host", ""), "serial": cfg.get("serial", ""), "hasCode": bool(cfg.get("code")),
                        "enabled": cfg.get("enabled", True), "status": st, "assign": self.assignments(cfg["id"]),
                        "nozzles": self.nozzles(cfg), "nozzleOf": self.slot_nozzles(cfg["id"])})
        return out

    # ---------- Düsen ----------
    def nozzles(self, cfg):
        return [dict(n) for n in (cfg.get("nozzles") or default_nozzles(cfg.get("type")))]

    def slot_nozzles(self, pid):
        return dict((self.store.setting("slotNozzles", {}) or {}).get(pid) or {})

    def set_nozzle(self, pid, key, nid):
        """Merkt sich, welche Düse ein Slot versorgt. Leere ID = keine Angabe."""
        cfg = next((p for p in self.configs() if p["id"] == pid), None)
        if not cfg:
            raise ValueError("Drucker nicht gefunden")
        if nid and nid not in {n["id"] for n in self.nozzles(cfg)}:
            raise ValueError("Düse gibt es an diesem Drucker nicht")
        with self.lock, self.store.lock:
            sn = self.store.setting("slotNozzles", {}) or {}
            m = sn.setdefault(pid, {})
            if nid:
                m[str(key)[:20]] = nid
            else:
                m.pop(str(key)[:20], None)
            self.store.set_setting("slotNozzles", sn)

    # ---------- Slots ----------
    def assignments(self, pid):
        return dict((self.store.setting("slots", {}) or {}).get(pid) or {})

    def assign(self, pid, key, sid, tag=None):
        with self.lock, self.store.lock:
            slots = self.store.setting("slots", {}) or {}
            if sid:
                for p, m in slots.items():            # Spule kann nur in einem Slot stecken
                    for k in [k for k, v in m.items() if v == sid and (p, k) != (pid, key)]:
                        m.pop(k)
            slots.setdefault(pid, {})
            if sid:
                slots[pid][key] = sid
            else:
                slots[pid].pop(key, None)
            self.store.set_setting("slots", slots)
            if sid and tag:
                s = self.store.get_spool(sid)
                if s and s.get("printerTag") != tag:
                    for o in self.store.all_spools():
                        if o["id"] != sid and o.get("printerTag") == tag:
                            o["printerTag"] = ""
                            self.store.put_spool(o, bump=False)
                    s["printerTag"] = tag
                    self.store.put_spool(s)

    def auto_assign(self, pid, slots):
        sig = tuple((s["key"], s["tag"], s.get("type"), s.get("color")) for s in slots)
        if self.tag_cache.get(pid) == sig:
            return
        self.tag_cache[pid] = sig
        cur = self.assignments(pid)
        tags = {s.get("printerTag"): s["id"] for s in self.store.all_spools() if s.get("printerTag")}
        for sl in slots:
            sid = tags.get(sl["tag"]) if sl["tag"] else None
            if sid and cur.get(sl["key"]) != sid:
                log(pid, "Spule automatisch erkannt in", sl["label"])
                self.assign(pid, sl["key"], sid)
        try:
            self.auto_match(pid, slots)
        except Exception as e:  # noqa: BLE001
            log(pid, "Zuordnung nach Material/Farbe:", e)

    @staticmethod
    def mat_key(m):
        m = re.sub(r"[^A-Z0-9]", "", str(m or "").upper())
        for w in ("BASIC", "MATTE", "SILK", "HF", "HS", "HYPER", "TOUGH", "PRO"):
            m = m.replace(w, "") if m != w else m
        return m

    def auto_match(self, pid, slots, keys=None):
        """Slots ohne Spule: passende Spule nach Material und Farbe suchen und zuordnen, wenn sie eindeutig ist."""
        cur = self.assignments(pid)
        taken = {v for m in (self.store.setting("slots", {}) or {}).values() for v in (m or {}).values()}
        spools = [s for s in self.store.all_spools() if float(s.get("remaining") or 0) > 0]
        out = {}
        for sl in slots:
            key = sl.get("key")
            if (keys is not None and key not in keys) or cur.get(key) or not sl.get("loaded") or not sl.get("type"):
                continue
            mk = self.mat_key(sl["type"])
            cand = []
            for s in spools:
                if s["id"] in taken or self.mat_key(s.get("material")) != mk:
                    continue
                if sl.get("tag") and s.get("printerTag") and s["printerTag"] != sl["tag"]:
                    continue
                dist = color_dist(sl.get("color") or "", s.get("hex") or "") if sl.get("color") else 0
                if dist <= 90:
                    cand.append((dist, s))
            cand.sort(key=lambda x: x[0])
            if cand and (len(cand) == 1 or cand[0][0] * 2 + 15 < cand[1][0]):
                s = cand[0][1]
                log(pid, "Spule nach Material/Farbe zugeordnet:", sl.get("label"), "→", s.get("id"))
                self.assign(pid, key, s["id"], sl.get("tag") or None)
                taken.add(s["id"])
                out[key] = s["id"]
        return out

    # ---------- Buchen ----------
    def deduct(self, cfg, job, grams_by_key):
        jid = f"{cfg['id']}:{int(job['start'])}"
        assign = job.get("assign") or {}
        live = self.assignments(cfg["id"])
        with self.store.lock:
            for key, g in grams_by_key.items():
                if g <= 0:
                    continue
                sid = assign.get(key) or live.get(key)
                s = self.store.get_spool(sid) if sid else None
                if not s:
                    continue
                d = -int(g + 0.5)
                if d == 0:
                    continue
                s["remaining"] = max(0, round(float(s.get("remaining") or 0) + d))
                s["updated"] = self.store.now_ms()
                lg = s.setdefault("log", [])
                if lg and lg[-1].get("j") == jid:
                    lg[-1]["d"] += d
                else:
                    lg.append({"t": self.store.now_ms(), "d": d, "k": "druck", "j": jid})
                s["log"] = lg[-50:]
                self.store.put_spool(s, ev={"k": "druck", "src": cfg.get("name") or "Drucker", "ref": jid})

    def record_job(self, cfg, name, state, start, usage, weigh, method, notes, assign, already_booked=False):
        conn = self.conns.get(cfg["id"])
        slots_now = (conn.status.get("slots") if conn else []) or []
        missing = {k for k in set(usage) | set(weigh) if not (assign.get(k) or self.assignments(cfg["id"]).get(k))}
        if missing:
            try:
                for k, sid in self.auto_match(cfg["id"], slots_now, missing).items():
                    notes = list(notes) + [f"{ {x['key']: x['label'] for x in slots_now}.get(k, k)}: Spule nach Material/Farbe zugeordnet"]
            except Exception as e:  # noqa: BLE001
                log(cfg.get("name"), "Zuordnung nach Material/Farbe:", e)
        usage = {k: g for k, g in usage.items() if g >= 0.05}
        job = {"start": start, "assign": assign}
        if not already_booked:
            self.deduct(cfg, job, usage)
        if hasattr(self.store, "label_job"):
            self.store.label_job(f"{cfg['id']}:{int(start)}", name)
        live = self.assignments(cfg["id"])
        labels = {s["key"]: s["label"] for s in slots_now}
        info = {s["key"]: s for s in slots_now}
        lines = []
        with self.store.lock:
            for key in sorted(set(usage) | set(weigh)):
                sid = assign.get(key) or live.get(key)
                s = self.store.get_spool(sid) if sid else None
                if key in weigh and s:
                    s["weighPending"] = True
                    self.store.put_spool(s)
                lines.append({"slot": labels.get(key) or key, "key": key, "spool": sid or "",
                              "name": " ".join(x for x in ((s or {}).get("brand", ""), (color_label(s) if s else "")) if x),
                              "g": round(usage.get(key, 0), 1), "weigh": key in weigh, "booked": bool(s) and key not in weigh,
                              "type": (info.get(key) or {}).get("type", ""), "color": (info.get(key) or {}).get("color", "")})
            jobs = self.store.setting("jobs", []) or []
            jobs.append({"printer": cfg.get("name") or cfg["id"], "pid": cfg["id"], "name": name, "state": state, "start": start * 1000,
                         "end": time.time() * 1000, "method": method, "notes": notes, "usage": lines})
            self.store.set_setting("jobs", jobs[-100:])
        log(cfg.get("name"), "Druck beendet:", name, state, method, lines)

    def book_line(self, printer, start, idx, sid):
        """Verbrauch eines Drucks nachträglich auf eine Spule buchen (Slot war beim Druck ohne Spule)."""
        with self.store.lock:
            jobs = self.store.setting("jobs", []) or []
            job = next((j for j in jobs if j.get("printer") == printer and abs(float(j.get("start") or 0) - float(start)) < 1), None)
            if not job or not (0 <= idx < len(job.get("usage") or [])):
                raise KeyError("Druck nicht gefunden")
            ln = job["usage"][idx]
            if ln.get("booked") or (ln.get("spool") and "booked" not in ln):
                raise ValueError("Dieser Verbrauch ist schon gebucht")
            if ln.get("weigh") or float(ln.get("g") or 0) <= 0:
                raise ValueError("Für diesen Slot ist kein Verbrauch bekannt – bitte die Spule wiegen")
            s = self.store.get_spool(sid)
            if not s:
                raise KeyError("Spule nicht gefunden")
            pid = job.get("pid") or next((c["id"] for c in self.configs() if (c.get("name") or c["id"]) == printer), "")
            d = -int(float(ln["g"]) + 0.5)
            s["remaining"] = max(0, round(float(s.get("remaining") or 0) + d))
            s["updated"] = self.store.now_ms()
            jid = f"{pid}:{int(float(start) / 1000)}"
            s["log"] = (s.get("log") or []) + [{"t": self.store.now_ms(), "d": d, "k": "druck", "j": jid}]
            s["log"] = s["log"][-50:]
            self.store.put_spool(s, ev={"k": "druck", "src": printer, "ref": jid, "job": job.get("name", ""),
                                        "note": "nachträglich zugeordnet"})
            ln.update(spool=sid, name=" ".join(x for x in (s.get("brand", ""), color_label(s)) if x), booked=True)
            self.store.set_setting("jobs", jobs)
        if pid and ln.get("key") and not self.assignments(pid).get(ln["key"]):
            self.assign(pid, ln["key"], sid)      # künftige Drucke aus diesem Slot gleich auf diese Spule
        return {"remaining": s["remaining"], "g": -d}
