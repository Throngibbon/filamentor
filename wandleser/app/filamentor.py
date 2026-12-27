"""Anbindung an Filamentor (eigene App, REST-API unter /api/...).

Genutzte Endpunkte (wie in der Filamentor-Weboberfläche):
  GET  /api/spools            -> Liste aller Spulen (Feld "nfc" = Tag-UID)
  GET  /api/printers          -> Drucker mit status.slots[] und assign{slot: spool_id}
  POST /api/printers/assign   -> {"printer": id, "slot": key, "spool": spool_id}
  GET  /api/settings          -> Verbindungstest

Düsen: ab Filamentor 1.7.4 aus /api/printers ("nozzles", "nozzleOf"); die gewählte Düse
geht als Feld "nozzle" an /api/printers/assign. Bei älteren Versionen gilt duesen.json.

mode: filamentor | mock   (mock = Testdaten aus printers.json/mock_spools.json)
"""
import base64
import json
import socket
import threading
import time
from pathlib import Path

from colors import color_label  # Farbname wie in Filamentor (Farbcode → deutscher Name)

import requests

TYPE_LABEL = {"bambu": "Bambu Lab", "creality": "Creality", "snapmaker": "Snapmaker"}


class FilamentorError(Exception):
    pass


class Filamentor:
    def __init__(self, cfg: dict, base_dir: Path):
        self.cfg = cfg
        self.base = base_dir
        self.mode = cfg.get("mode", "filamentor")
        self.url = cfg.get("base_url", "").rstrip("/")
        self.timeout = float(cfg.get("timeout", 5))
        self.s = requests.Session()
        if cfg.get("auth_header") and cfg.get("auth_value"):
            self.s.headers[cfg["auth_header"]] = cfg["auth_value"]
        if cfg.get("basic_password"):
            tok = base64.b64encode(f"{cfg.get('basic_user', '')}:{cfg['basic_password']}".encode()).decode()
            self.s.headers["Authorization"] = "Basic " + tok
        self.ok = self.mode == "mock"
        self._spools, self._spools_t = [], 0.0
        self._raw_printers = []
        self._lock = threading.Lock()
        self.reader_id = str(cfg.get("station_id") or socket.gethostname())

    # ---------------- HTTP ----------------
    def _req(self, method, path, body=None):
        try:
            r = self.s.request(method, self.url + path, json=body, timeout=self.timeout)
        except requests.RequestException as e:
            self.ok = False
            raise FilamentorError(f"Filamentor nicht erreichbar ({e.__class__.__name__})")
        if r.status_code == 401:
            self.ok = False
            raise FilamentorError("Filamentor verlangt eine Anmeldung – Zugangsdaten in config.yaml prüfen")
        self.ok = True
        try:
            data = r.json() if r.content else {}
        except ValueError:
            data = {"error": r.text[:200]}
        if r.status_code >= 400:
            raise FilamentorError(data.get("error") or f"Filamentor meldet HTTP {r.status_code}")
        return data

    def _local(self, name, default):
        p = self.base / name
        return json.loads(p.read_text("utf-8")) if p.exists() else default

    # ---------------- Spulen ----------------
    def spools(self, max_age=10):
        if self.mode == "mock":
            return self._local("mock_spools.json", [])
        with self._lock:
            if time.time() - self._spools_t > max_age:
                self._spools, self._spools_t = self._req("GET", "/api/spools"), time.time()
            return self._spools

    def _slot_of(self, spool_id):
        for p in self._raw_printers:
            for key, sid in (p.get("assign") or {}).items():
                if sid == spool_id:
                    lab = next((s.get("label") for s in (p.get("status") or {}).get("slots", []) if s.get("key") == key), key)
                    return f"{p.get('name')} · {lab}"
        return ""

    def _conv_spool(self, s):
        if not s:
            return None
        if self.mode == "mock":
            return dict(s)
        return {
            "id": s.get("id"), "tag_uid": s.get("nfc") or None,
            "brand": s.get("brand", ""), "material": s.get("material", ""),
            "color_name": color_label(s), "color_hex": s.get("hex") or "#888888",
            "remaining_g": round(float(s.get("remaining") or 0)), "total_g": round(float(s.get("net") or 0)),
            "diameter": s.get("diameter"),
            "location": self._slot_of(s.get("id")) or s.get("location") or "",
        }

    def spool_by_id(self, spool_id):
        for fresh in (10, 0):
            hit = next((s for s in self.spools(fresh) if str(s.get("id")) == str(spool_id)), None)
            if hit:
                return self._conv_spool(hit)
        return None

    def spool_by_tag(self, uid):
        uid = uid.upper()
        key = "tag_uid" if self.mode == "mock" else "nfc"
        for fresh in (10, 0):   # erst Zwischenspeicher, dann frisch laden (neu angelegte Spule)
            hit = next((s for s in self.spools(fresh) if str(s.get(key) or "").upper() == uid), None)
            if hit:
                return self._conv_spool(hit)
        return None

    # ---------------- Drucker ----------------
    def _nozzles(self, p):
        if p.get("nozzles"):                       # Filamentor ab 1.7.4 liefert die Düsen selbst
            return [{"id": n.get("id"), "name": n.get("name"), "diameter": n.get("diameter"),
                     "material": n.get("material", "")} for n in p["nozzles"]]
        cfg = self._local("duesen.json", {})
        n = cfg.get("drucker", {}).get(p["id"]) or cfg.get("drucker", {}).get(p.get("name", "")) \
            or cfg.get("typ", {}).get(p.get("type", "")) or cfg.get("standard")
        return n or [{"id": "N1", "name": "Düse", "diameter": 0.4, "material": ""}]

    def printers(self):
        if self.mode == "mock":
            return self._local("printers.json", {"printers": []})["printers"]
        raw = self._req("GET", "/api/printers")
        self._raw_printers = raw
        by_id = {s.get("id"): s for s in self.spools()}
        out = []
        for p in raw:
            if p.get("enabled") is False:
                continue
            st = p.get("status") or {}
            assign = p.get("assign") or {}
            noz_of = p.get("nozzleOf") or {}
            slots = []
            for sl in self._slot_list(p):
                sp = by_id.get(assign.get(sl.get("key")))
                slots.append({"id": sl.get("key"), "name": sl.get("label") or sl.get("key"),
                              "spool": self._conv_spool(sp) if sp else None,
                              "nozzle": noz_of.get(sl.get("key"))})
            out.append({
                "id": p.get("id"), "name": p.get("name") or p.get("id"),
                "group": TYPE_LABEL.get(p.get("type"), p.get("type") or ""),
                "model": (st.get("note") if (st.get("note") or "").startswith(TYPE_LABEL.get(p.get("type"), "?"))
                          else " ".join(x for x in [TYPE_LABEL.get(p.get("type"), ""), st.get("note") or ""] if x)) or p.get("host", ""),
                "online": bool(st.get("connected")),
                "slots": slots, "nozzles": self._nozzles(p),
            })
        return [self._lager()] + sorted(out, key=lambda x: x["name"].lower())

    # ---------------- Lager als Ziel ----------------
    LAGER = "lager"

    def _lager(self, spools=None):
        """Eintrag „Lager“ ganz oben in der Druckerliste: Spule aus dem Drucker nehmen und einen Lagerort setzen.
        Die Lagerorte sind die, die in Filamentor schon an Spulen vergeben sind."""
        locs = sorted({str(s.get("location") or "").strip() for s in (spools if spools is not None else self.spools())}
                      - {"", "Bestellt"}, key=str.lower) or ["Lager"]
        return {"id": self.LAGER, "name": "Lager", "group": "Lager", "model": "Spule zurück ins Lager",
                "online": True, "lager": True, "nozzles": [],
                "slots": [{"id": l, "name": l, "spool": None, "nozzle": None} for l in locs]}

    def to_lager(self, spool_id, location):
        """Spule aus jedem Drucker-Slot nehmen und den Lagerort in Filamentor setzen."""
        for p in self._req("GET", "/api/printers"):
            for key, sid in (p.get("assign") or {}).items():
                if sid == spool_id:
                    self._req("POST", "/api/printers/assign",
                              {"printer": p["id"], "slot": key, "spool": "", "reader": self.reader_id})
        raw = next((s for s in self.spools(0) if str(s.get("id")) == str(spool_id)), None)
        if raw is None:
            raise FilamentorError("Spule nicht gefunden")
        if location and raw.get("location") != location:
            self._req("POST", "/api/spools", dict(raw, location=location))
        self._spools_t = 0
        return {"ok": True}

    # ---------------- Slots auch ohne Verbindung ----------------
    def _slot_list(self, p):
        """Slots eines Druckers. Ist er gerade nicht verbunden, gelten die zuletzt gesehenen Slots
        (slots_cache.json), sonst die belegten Slots und der externe Spulenhalter."""
        pid, live = str(p.get("id")), [{"key": x.get("key"), "label": x.get("label") or x.get("key")}
                                        for x in (p.get("status") or {}).get("slots") or [] if x.get("key")]
        path = self.base / "slots_cache.json"
        try:
            cache = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            cache = {}
        if live:
            if cache.get(pid) != live:
                cache[pid] = live
                try:
                    path.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
                except OSError:
                    pass
            return live
        if cache.get(pid):
            return cache[pid]
        keys = list((p.get("assign") or {}).keys())
        if p.get("type") in ("creality", "bambu") and "ext" not in keys:
            keys.append("ext")
        names = {"ext": "Extern", "ext2": "Extern 2"}
        return [{"key": k, "label": names.get(k, k)} for k in keys]

    # ---------------- Zuweisen ----------------
    def assign(self, b: dict):
        entry = dict(b, station=self.cfg.get("station_name", "nfc-wandleser"), t=int(time.time()))
        with open(self.base / "zuweisungen.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
        if self.mode == "mock":
            return {"ok": True}
        if b["printer_id"] == self.LAGER:
            return self.to_lager(b["spool_id"], b["slot_id"])
        res = self._req("POST", "/api/printers/assign",
                        {"printer": b["printer_id"], "slot": b["slot_id"], "spool": b["spool_id"],
                         "nozzle": b.get("nozzle_id"), "reader": self.reader_id})
        self._spools_t = 0
        return res

    # ---------------- In der App sichtbar (ab Filamentor 1.11) ----------------
    def report(self, name, version, nfc_ok):
        """Lebenszeichen: Filamentor zeigt den Wandleser unter Einstellungen → NFC-Wandleser."""
        if self.mode == "mock":
            return
        try:
            self._req("POST", "/api/readers/report", {"id": self.reader_id, "name": name, "version": version, "nfc": nfc_ok})
        except FilamentorError:
            pass                        # ältere App kennt das noch nicht, oder NAS gerade weg

    def scan(self, uid, spool_id):
        if self.mode == "mock":
            return
        try:
            self._req("POST", "/api/readers/scan", {"reader": self.reader_id, "uid": uid, "spool": spool_id or ""})
        except FilamentorError:
            pass

    def ping(self):
        if self.mode == "mock":
            return True
        try:
            self._req("GET", "/api/settings")
        except FilamentorError:
            pass
        return self.ok
