"""NFC-Wandleser: Geräte, die sich bei der App melden (Status, Scans, Zuweisungen).

Ein Wandleser schickt alle 30 s POST /api/readers/report mit seinem Zustand und meldet jeden Scan
über POST /api/readers/scan. Zuweisungen kommen wie bisher über /api/printers/assign, mit dem Feld
"reader". Die Liste liegt in data/wandleser.json; je Gerät bleiben die letzten 30 Ereignisse.
"""
import json
import os
import threading
import time

ONLINE_S = 90          # so lange nach der letzten Meldung gilt ein Wandleser als verbunden
KEEP = 30              # Ereignisse je Wandleser
SAVE_EVERY_S = 300     # reine Lebenszeichen werden höchstens so oft gespeichert


def _now_ms():
    return int(time.time() * 1000)


class Readers:
    def __init__(self, path):
        self.path = path
        self.lock = threading.RLock()
        self.saved = 0.0
        try:
            with open(path, encoding="utf-8") as f:
                self.r = {k: v for k, v in json.load(f).items() if isinstance(v, dict)}
        except (OSError, ValueError):
            self.r = {}

    def _save(self, force=True):
        if not force and time.time() - self.saved < SAVE_EVERY_S:
            return
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.r, f, ensure_ascii=False)
        os.replace(tmp, self.path)
        self.saved = time.time()

    @staticmethod
    def _id(v):
        return "".join(c for c in str(v or "") if c.isascii() and (c.isalnum() or c in "-_.")).strip(".")[:40]

    def report(self, b, ip):
        rid = self._id(b.get("id")) or self._id(ip)
        if not rid:
            raise ValueError("Wandleser ohne Kennung")
        with self.lock:
            r = self.r.get(rid)
            new = r is None
            if new:
                r = self.r[rid] = {"id": rid, "log": [], "first": _now_ms()}
            before = (r.get("name"), r.get("version"), r.get("ip"), r.get("nfc"))
            r["name"] = str(b.get("name") or r.get("name") or "Wandleser")[:40]
            r["version"] = str(b.get("version") or "")[:20]
            r["ip"] = ip
            r["nfc"] = bool(b.get("nfc"))
            r["last"] = _now_ms()
            self._save(force=new or before != (r["name"], r["version"], r["ip"], r["nfc"]))
        return rid

    def add(self, rid, entry, ip=""):
        rid = self._id(rid)
        if not rid:
            return
        with self.lock:
            r = self.r.get(rid)
            if r is None:                       # Ereignis vor der ersten Meldung: Gerät trotzdem anlegen
                r = self.r[rid] = {"id": rid, "name": "Wandleser", "log": [], "first": _now_ms(), "ip": ip}
            r["last"] = _now_ms()
            r["log"] = ([{"t": _now_ms(), **entry}] + r.get("log", []))[:KEEP]
            self._save()

    def delete(self, rid):
        with self.lock:
            if self.r.pop(self._id(rid), None) is None:
                raise KeyError("Wandleser nicht gefunden")
            self._save()

    def list(self):
        now = _now_ms()
        with self.lock:
            out = [{**r, "online": now - r.get("last", 0) < ONLINE_S * 1000} for r in self.r.values()]
        return sorted(out, key=lambda r: (r.get("name") or "").lower())
