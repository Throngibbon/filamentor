"""Filamentor – Etiketten direkt auf einem Brother QL-800 drucken (USB am NAS).

Der Browser zeichnet das Etikett und schickt es als 1-Bit-Raster (eine Zeile = Breite des bedruckbaren Bereichs).
Hier wird daraus der Brother-Rasterbefehlssatz und an das Gerät geschrieben (Linux: /dev/usb/lp0).
Nur Python-Standardbibliothek.

Wichtig am QL-800: „Editor Lite“ muss AUS sein (grüne LED aus, Taste gedrückt halten),
sonst meldet er sich als USB-Stick statt als Drucker.
"""
import base64
import os
import struct
import threading

# Brother-Etiketten für den QL-800 (Werte wie im Brother-Rasterhandbuch / brother_ql):
# Breite und Länge in mm, bedruckbare Punkte (Breite, Länge; 0 = Endlos), Abstand vom rechten Rand in Punkten
LABELS = {
    "62":     {"name": "DK-22205 · 62 mm endlos",   "w": 62, "l": 0,   "dots": (696, 0),    "off": 12},
    "29":     {"name": "DK-22210 · 29 mm endlos",   "w": 29, "l": 0,   "dots": (306, 0),    "off": 6},
    "62x29":  {"name": "DK-11209 · 62 × 29 mm",     "w": 62, "l": 29,  "dots": (696, 271),  "off": 12},
    "62x100": {"name": "DK-11202 · 62 × 100 mm",    "w": 62, "l": 100, "dots": (696, 1109), "off": 12},
    "29x90":  {"name": "DK-11201 · 29 × 90 mm",     "w": 29, "l": 90,  "dots": (306, 991),  "off": 6},
    "29x42":  {"name": "DK-11203 · 29 × 42 mm",     "w": 29, "l": 42,  "dots": (306, 425),  "off": 6},
    "17x54":  {"name": "DK-11204 · 17 × 54 mm",     "w": 17, "l": 54,  "dots": (165, 566),  "off": 0},
}
DPI = 300
LINE_BYTES = 90                       # 720 Punkte je Rasterzeile
DEFAULT_DEVICE = "/dev/usb/lp0"
_lock = threading.Lock()

ERR1 = {0x01: "Kein Etikett eingelegt", 0x02: "Etikettenrolle zu Ende", 0x04: "Schneidwerk blockiert",
        0x10: "Drucker ist beschäftigt", 0x20: "Drucker ist aus", 0x80: "Lüfterfehler"}
ERR2 = {0x01: "Falsche Etikettenrolle", 0x04: "Übertragungsfehler", 0x10: "Deckel offen",
        0x40: "Etikett wird nicht transportiert", 0x80: "Systemfehler"}
MEDIA = {0x0A: "endlos", 0x0B: "Einzeletiketten", 0x00: "keine Rolle"}


class LabelError(Exception):
    pass


def label_info():
    return [{"id": k, **{x: v[x] for x in ("name", "w", "l")}, "dots": list(v["dots"])} for k, v in LABELS.items()]


def dots_for(label_id, length_mm=None):
    lab = LABELS.get(label_id)
    if not lab:
        raise LabelError("Unbekanntes Etikett")
    pw, ph = lab["dots"]
    if not ph:                                            # Endlosband: Länge frei wählbar
        L = float(length_mm or 40)
        if not 12 <= L <= 500:
            raise LabelError("Länge muss zwischen 12 und 500 mm liegen")
        ph = int(round(L / 25.4 * DPI))
    return pw, ph


def _line(row, pw, off):
    """Eine Bildzeile (pw Punkte, MSB zuerst) in eine 720-Punkte-Druckerzeile: gespiegelt und mit Randabstand."""
    out = bytearray(LINE_BYTES)
    for x in range(pw):
        if row[x >> 3] & (0x80 >> (x & 7)):
            b = off + (pw - 1 - x)
            out[b >> 3] |= 0x80 >> (b & 7)
    return bytes(out)


def build_job(label_id, bits, pw, ph, copies=1, length_mm=None):
    """Druckauftrag für den QL-800. bits: Zeilen zu je ceil(pw/8) Bytes, 1 = schwarz."""
    lab = LABELS.get(label_id)
    if not lab:
        raise LabelError("Unbekanntes Etikett")
    epw, eph = dots_for(label_id, length_mm)
    if lab["l"] == 0 and 142 <= ph <= 5906:              # Endlosband: Zeilenzahl vom Browser übernehmen (12–500 mm)
        eph = ph
    if (pw, ph) != (epw, eph):
        raise LabelError(f"Bildgröße {pw} × {ph} passt nicht zum Etikett ({epw} × {eph})")
    rb = (pw + 7) // 8
    if len(bits) != rb * ph:
        raise LabelError("Bilddaten unvollständig")
    copies = max(1, min(50, int(copies or 1)))
    lines = b"".join(b"g\x00\x5a" + _line(bits[r * rb:(r + 1) * rb], pw, lab["off"]) for r in range(ph))
    endless = lab["l"] == 0
    job = bytearray(b"\x00" * 400 + b"\x1b\x40")         # Puffer leeren, initialisieren
    for page in range(copies):
        job += b"\x1b\x69\x61\x01"                       # Rastermodus
        flags = 0x80 | 0x02 | 0x04 | 0x40 | (0 if endless else 0x08)
        job += b"\x1b\x69\x7a" + bytes([flags, 0x0A if endless else 0x0B, lab["w"], lab["l"]])
        job += struct.pack("<L", ph) + bytes([0 if page == 0 else 1, 0])
        job += b"\x1b\x69\x4d\x40"                       # automatisch schneiden
        job += b"\x1b\x69\x41\x01"                       # nach jedem Etikett
        job += b"\x1b\x69\x4b\x08"                       # am Ende schneiden
        job += b"\x1b\x69\x64" + struct.pack("<H", 35 if endless else 0)
        job += b"\x4d\x00"                               # ohne Kompression
        job += lines
        job += b"\x1a" if page == copies - 1 else b"\x0c"
    return bytes(job)


def _read_status(fd, timeout=2.0):
    res = {}

    def rd():
        try:
            res["d"] = os.read(fd, 32)
        except OSError as e:
            res["e"] = e
    t = threading.Thread(target=rd, daemon=True)
    t.start()
    t.join(timeout)
    d = res.get("d")
    return d if d and len(d) >= 32 else None


def parse_status(d):
    errs = [txt for bit, txt in ERR1.items() if d[8] & bit] + [txt for bit, txt in ERR2.items() if d[9] & bit]
    return {"model": d[4], "mediaWidth": d[10], "mediaLength": d[17], "mediaType": MEDIA.get(d[11], hex(d[11])),
            "errors": errs, "phase": d[19]}


def status(device=DEFAULT_DEVICE):
    """Fragt den Drucker nach seinem Zustand (eingelegte Rolle, Fehler)."""
    if not os.path.exists(device):
        return {"ok": False, "found": False, "msg": f"{device} nicht gefunden – Drucker per USB am NAS angeschlossen, "
                                                     "eingeschaltet, „Editor Lite“ aus und in docker-compose.yml unter devices eingetragen?"}
    with _lock:
        try:
            fd = os.open(device, os.O_RDWR)
        except OSError as e:
            return {"ok": False, "found": True, "msg": f"Drucker belegt oder keine Berechtigung: {e.strerror}"}
        try:
            os.write(fd, b"\x00" * 400 + b"\x1b\x40" + b"\x1b\x69\x53")
            d = _read_status(fd)
        finally:
            os.close(fd)
    if not d:
        return {"ok": True, "found": True, "msg": "Drucker gefunden (keine Statusantwort)"}
    st = parse_status(d)
    roll = ""
    if st["mediaWidth"]:
        roll = f"{st['mediaWidth']} mm {st['mediaType']}" + (f", {st['mediaLength']} mm lang" if st["mediaLength"] else "")
    st.update(ok=not st["errors"], found=True, roll=roll,
              msg=("; ".join(st["errors"]) if st["errors"] else "Bereit" + (f" – eingelegt: {roll}" if roll else "")))
    return st


def roll_matches(st, label_id):
    lab = LABELS[label_id]
    if not st.get("mediaWidth"):
        return None
    return st["mediaWidth"] == lab["w"] and (st.get("mediaLength") or 0) == lab["l"]


def print_label(device, label_id, data_b64, pw, ph, copies=1, length_mm=None):
    bits = base64.b64decode(data_b64 or "", validate=False)
    job = build_job(label_id, bits, int(pw), int(ph), copies, length_mm)
    st = status(device)
    if not st.get("found"):
        raise LabelError(st["msg"])
    if st.get("errors"):
        raise LabelError("Drucker meldet: " + "; ".join(st["errors"]))
    if roll_matches(st, label_id) is False:
        raise LabelError(f"Eingelegt ist {st['roll']}, gewählt ist {LABELS[label_id]['name']} – Rolle oder Auswahl ändern")
    with _lock:
        try:
            fd = os.open(device, os.O_WRONLY)
        except OSError as e:
            raise LabelError(f"Drucker nicht erreichbar: {e.strerror}")
        try:
            view = memoryview(job)
            while view:
                n = os.write(fd, view[:16384])
                view = view[n:]
        finally:
            os.close(fd)
    return {"ok": True, "bytes": len(job), "copies": max(1, min(50, int(copies or 1)))}


# ------------------------------------------------------------------ Druck-Brücke (Drucker am PC)
# Der PC holt fertige Druckaufträge beim NAS ab (Programm tools/druckbruecke/filamentor-druckbruecke.ps1)
# und schickt sie unverändert an den Brother-Treiber (RAW). So geht der Druck von jedem Gerät aus.
import time as _time
import uuid as _uuid

BRIDGE_PICKUP_S = 45                   # so lange wartet ein Auftrag auf die Abholung
BRIDGE_ONLINE_S = 15                   # Brücke gilt als verbunden, wenn sie sich zuletzt vor so vielen Sekunden gemeldet hat


class Bridge:
    def __init__(self):
        self.lock = threading.Lock()
        self.jobs = {}                 # id → Auftrag
        self.seen = 0.0
        self.info = {}

    def _expire(self):
        now = _time.time()
        for j in self.jobs.values():
            if j["state"] == "wait" and now - j["created"] > BRIDGE_PICKUP_S:
                j.update(state="error", msg="Druck-Brücke hat den Auftrag nicht abgeholt – läuft das Programm auf dem PC?", data=None)
        for k in [k for k, j in self.jobs.items() if now - j["created"] > 600]:
            del self.jobs[k]

    def submit(self, label_id, data_b64, pw, ph, copies=1, length_mm=None):
        bits = base64.b64decode(data_b64 or "", validate=False)
        job = build_job(label_id, bits, int(pw), int(ph), copies, length_mm)
        jid = _uuid.uuid4().hex[:12]
        with self.lock:
            self._expire()
            if sum(1 for j in self.jobs.values() if j["state"] == "wait") >= 20:
                raise LabelError("Zu viele Aufträge in der Warteschlange")
            self.jobs[jid] = {"id": jid, "state": "wait", "msg": "", "created": _time.time(), "data": job,
                              "label": label_id, "copies": max(1, min(50, int(copies or 1)))}
        return {"queued": jid, "online": self.online()}

    def next(self, info=None):
        with self.lock:
            self.seen = _time.time()
            if info:
                self.info = {k: str(v)[:80] for k, v in info.items() if k in ("pc", "printer", "version")}
            self._expire()
            for j in sorted(self.jobs.values(), key=lambda j: j["created"]):
                if j["state"] == "wait":
                    j["state"] = "printing"
                    return {"id": j["id"], "label": j["label"], "copies": j["copies"],
                            "data": base64.b64encode(j["data"]).decode()}
        return None

    def done(self, jid, ok, msg=""):
        with self.lock:
            j = self.jobs.get(jid)
            if not j:
                return False
            j.update(state="done" if ok else "error", msg=str(msg or "")[:300], data=None)
            return True

    def job(self, jid):
        with self.lock:
            self._expire()
            j = self.jobs.get(jid)
            return {k: j[k] for k in ("id", "state", "msg")} if j else {"id": jid, "state": "error", "msg": "Auftrag unbekannt"}

    def online(self):
        return _time.time() - self.seen < BRIDGE_ONLINE_S

    def status(self):
        on = self.online()
        ago = int(_time.time() - self.seen) if self.seen else None
        if on:
            msg = f"Druck-Brücke verbunden – {self.info.get('printer') or 'Drucker'} am PC {self.info.get('pc') or ''}".strip()
        elif self.seen:
            msg = f"Druck-Brücke zuletzt vor {ago} s gemeldet – Programm auf dem PC starten"
        else:
            msg = "Druck-Brücke noch nie verbunden – Programm auf dem PC einrichten (Einstellungen → Etikettendrucker)"
        return {"ok": on, "found": on, "bridge": True, "msg": msg, **self.info}


bridge = Bridge()


def bridge_zip(server, token, printer=""):
    """Fertig eingerichtetes Paket der Druck-Brücke für Windows (Adresse und Token schon eingetragen)."""
    import io
    import zipfile
    here = os.path.dirname(os.path.abspath(__file__))
    with open(os.path.join(here, "web", "druckbruecke.ps1"), encoding="utf-8-sig") as f:
        ps = f.read()
    q = lambda v: str(v or "").replace("'", "''")
    ps = ps.replace("%%SERVER%%", q(server)).replace("%%TOKEN%%", q(token)).replace("%%PRINTER%%", q(printer))
    start = ('@echo off\r\ntitle Filamentor Druck-Bruecke\r\n'
             'powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0filamentor-druckbruecke.ps1"\r\npause\r\n')
    auto = ('@echo off\r\nrem Legt eine Verknuepfung in den Autostart: die Druck-Bruecke startet dann unsichtbar mit Windows.\r\n'
            'powershell -NoProfile -ExecutionPolicy Bypass -Command "$s=(New-Object -ComObject WScript.Shell).CreateShortcut('
            '[Environment]::GetFolderPath(\'Startup\')+\'\\Filamentor Druck-Bruecke.lnk\');'
            '$s.TargetPath=\'powershell.exe\';'
            '$s.Arguments=\'-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File \\\"%~dp0filamentor-druckbruecke.ps1\\\"\';'
            '$s.WorkingDirectory=\'%~dp0\';$s.Save()"\r\n'
            'echo Autostart eingerichtet. Die Druck-Bruecke startet ab jetzt mit Windows.\r\npause\r\n')
    readme = ("Filamentor Druck-Bruecke (Windows)\r\n\r\n"
              "1. Ordner an einen festen Platz kopieren, z. B. Dokumente\\Filamentor-Druckbruecke.\r\n"
              "2. Brother-Treiber fuer den QL-800 installieren (brother.de) und den Drucker per USB anschliessen.\r\n"
              "   Am Drucker \"Editor Lite\" ausschalten (Taste halten, bis die gruene LED aus ist).\r\n"
              "3. Start.bat doppelklicken. Im Fenster muss \"Mit Filamentor verbunden\" stehen.\r\n"
              "4. Optional: \"Autostart einrichten.bat\" - dann laeuft die Bruecke unsichtbar mit Windows.\r\n\r\n"
              "Server und Token stehen oben in filamentor-druckbruecke.ps1 und koennen dort geaendert werden.\r\n")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        d = "Filamentor-Druckbruecke/"
        z.writestr(d + "filamentor-druckbruecke.ps1", "\ufeff" + ps)
        z.writestr(d + "Start.bat", start)
        z.writestr(d + "Autostart einrichten.bat", auto)
        z.writestr(d + "LIESMICH.txt", readme)
    return buf.getvalue()
