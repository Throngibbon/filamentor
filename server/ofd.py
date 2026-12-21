"""Open Filament Database (OFD) – offener Filament-Katalog von https://openfilamentdatabase.org (MIT-Lizenz).

Filamentor nutzt die statische REST-API (https://api.openfilamentdatabase.org/api/v1/):
  brands/index.json                                   alle Hersteller
  brands/{b}/index.json                               Materialien eines Herstellers
  brands/{b}/materials/{m}/index.json                 Filamentlinien
  brands/{b}/materials/{m}/filaments/{f}/index.json   Filament (Dichte, Temperaturen) + Farben
  .../filaments/{f}/variants/{v}.json                 Farbe mit Spulengrößen (Gewicht, Durchmesser, Leerspule)

Jede Antwort wird im Datenordner zwischengespeichert (24 h); ohne Internet wird der letzte Stand benutzt.
Eine Spule merkt sich ihre Verknüpfung in s["ofd"] = {"b","m","f","v","size"} und wird beim Abgleich
mit den Katalogdaten aktualisiert. Das Restgewicht wird dabei nie verändert.
"""
import hashlib
import json
import os
import re
import threading
import time
import unicodedata
import urllib.error
import urllib.request

BASE = os.environ.get("OFD_URL", "https://api.openfilamentdatabase.org/api/v1").rstrip("/")
TTL_S = 24 * 3600
SLUG_RE = re.compile(r"^[A-Za-z0-9_.+\-]{1,80}$")


class OfdError(Exception):
    pass


def _slug(x, what):
    x = str(x or "").strip()
    if not SLUG_RE.match(x) or ".." in x:
        raise OfdError(f"Ungültige Angabe: {what}")
    return x


def norm(t):
    """Für Vergleiche: klein, ohne Akzente und Sonderzeichen."""
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


class Catalog:
    def __init__(self, data_dir):
        self.dir = os.path.join(data_dir, "ofd")
        os.makedirs(self.dir, exist_ok=True)
        self.lock = threading.Lock()
        self.opener = urllib.request.build_opener()

    # ---------- Zugriff mit Zwischenspeicher ----------
    def get(self, rel, fresh=False):
        rel = rel.lstrip("/")
        f = os.path.join(self.dir, hashlib.sha1(rel.encode()).hexdigest()[:20] + ".json")
        age = time.time() - os.path.getmtime(f) if os.path.exists(f) else None
        if age is not None and age < TTL_S and not fresh:
            with open(f, encoding="utf-8") as fh:
                return json.load(fh)
        try:
            req = urllib.request.Request(f"{BASE}/{rel}", headers={"User-Agent": "Filamentor"})
            raw = self.opener.open(req, timeout=15).read(20 * 1024 * 1024)
            data = json.loads(raw.decode("utf-8"))
        except urllib.error.HTTPError as e:
            if e.code == 404:
                raise OfdError("Im Katalog nicht (mehr) vorhanden: " + rel)
            data = None
        except Exception:
            data = None
        if data is None:
            if age is not None:                       # offline: letzten Stand nehmen
                with open(f, encoding="utf-8") as fh:
                    return json.load(fh)
            raise OfdError("Open Filament Database nicht erreichbar – hat das NAS Internet?")
        tmp = f + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        os.replace(tmp, f)
        return data

    def stamp(self):
        """Erstellungszeitpunkt des Katalogs – ändert sich bei jeder Aktualisierung der Datenbank."""
        d = self.get("brands/index.json", fresh=True)
        return str(d.get("generated_at") or d.get("version") or "")

    # ---------- Katalog durchblättern ----------
    def brands(self):
        d = self.get("brands/index.json")
        return [{"slug": b.get("slug"), "name": b.get("name"), "materials": b.get("material_count", 0)}
                for b in d.get("brands", []) if b.get("slug") and b.get("name")]

    def materials(self, b):
        b = _slug(b, "Hersteller")
        d = self.get(f"brands/{b}/index.json")
        return {"brand": d.get("name") or b,
                "materials": [{"slug": m.get("slug"), "name": m.get("material") or m.get("slug"), "count": m.get("filament_count", 0)}
                              for m in d.get("materials", []) if m.get("slug")]}

    def filaments(self, b, m):
        b, m = _slug(b, "Hersteller"), _slug(m, "Material")
        d = self.get(f"brands/{b}/materials/{m}/index.json")
        return [{"slug": f.get("slug"), "name": f.get("name") or f.get("slug"), "variants": f.get("variant_count", 0)}
                for f in d.get("filaments", []) if f.get("slug")]

    def filament(self, b, m, f, fresh=False):
        b, m, f = _slug(b, "Hersteller"), _slug(m, "Material"), _slug(f, "Filament")
        d = self.get(f"brands/{b}/materials/{m}/filaments/{f}/index.json", fresh)
        d["variants"] = [{"slug": v.get("slug"), "name": v.get("name"), "hex": v.get("color_hex") or "",
                          "discontinued": bool(v.get("discontinued"))} for v in d.get("variants", []) if v.get("slug")]
        return d

    def variant(self, b, m, f, v, fresh=False):
        b, m, f, v = _slug(b, "Hersteller"), _slug(m, "Material"), _slug(f, "Filament"), _slug(v, "Farbe")
        d = self.get(f"brands/{b}/materials/{m}/filaments/{f}/variants/{v}.json", fresh)
        d["sizes"] = [{"id": s.get("id"), "weight": s.get("filament_weight"), "diameter": s.get("diameter"),
                       "empty": s.get("empty_spool_weight"), "refill": bool(s.get("spool_refill")),
                       "gtin": s.get("gtin") or s.get("ean") or ""} for s in d.get("sizes", []) if isinstance(s, dict)]
        return d

    # ---------- Spule mit Katalogdaten füllen ----------
    def details(self, link, fresh=False):
        b, m, f, v = (link.get(k) for k in ("b", "m", "f", "v"))
        brand = self.materials(b)["brand"]
        fil = self.filament(b, m, f, fresh)
        var = self.variant(b, m, f, v, fresh)
        size = None
        sizes = [s for s in var["sizes"] if s.get("weight")]
        if link.get("size"):
            size = next((s for s in sizes if s["id"] == link["size"]), None)
        if size is None and sizes:
            size = next((s for s in sizes if not s["refill"] and abs(float(s.get("diameter") or 1.75) - 1.75) < 0.1), sizes[0])
        return brand, fil, var, size

    def apply(self, spool, link, fresh=False):
        """Schreibt Katalogwerte in die Spule. Gibt die geänderten Felder zurück (Restgewicht bleibt unangetastet)."""
        brand, fil, var, size = self.details(link, fresh)
        new = {"brand": brand, "material": fil.get("material") or link.get("m"), "colorName": var.get("name") or ""}
        if re.match(r"^#[0-9A-Fa-f]{6}$", str(var.get("color_hex") or "")):
            new["hex"] = var["color_hex"].lower()
        if fil.get("density"):
            new["density"] = float(fil["density"])
        lo, hi = fil.get("min_print_temperature"), fil.get("max_print_temperature")
        if lo and hi:
            new["temp"] = f"{lo}–{hi} °C"
        elif lo or hi:
            new["temp"] = f"{lo or hi} °C"
        blo, bhi = fil.get("min_bed_temperature"), fil.get("max_bed_temperature")
        if blo and bhi:
            new["bedTemp"] = f"{blo}–{bhi} °C" if blo != bhi else f"{blo} °C"
        elif blo or bhi:
            new["bedTemp"] = f"{blo or bhi} °C"
        if size:
            if size.get("weight"):
                new["net"] = float(size["weight"])
            if size.get("diameter"):
                new["diameter"] = f"{float(size['diameter']):g}"
            if size.get("empty") and spool.get("tareSrc") not in ("preset", "manual"):
                new["tare"] = float(size["empty"])    # eigene Leerspule (Refill) wird nie überschrieben
        line = fil.get("name") or ""
        link = dict(link, size=(size or {}).get("id") or link.get("size") or "", name=line, synced=int(time.time()))
        changed = {k: v for k, v in new.items() if spool.get(k) != v}
        spool.update(new)
        spool["ofd"] = link
        return changed

    # ---------- Vorschläge für noch nicht verknüpfte Spulen ----------
    def suggest(self, spool, brands=None):
        brands = brands or self.brands()
        bn = norm(spool.get("brand"))
        if not bn:
            return None
        cand = [b for b in brands if norm(b["name"]) == bn] or \
               [b for b in brands if bn in norm(b["name"]) or norm(b["name"]) in bn]
        if not cand:
            return None
        b = cand[0]
        mats = self.materials(b["slug"])["materials"]
        mn = norm(spool.get("material"))
        mat = next((m for m in mats if norm(m["name"]) == mn), None)
        if not mat:
            return None
        cn = norm(spool.get("colorName"))
        hx = str(spool.get("hex") or "").lower()
        best = None
        for fl in self.filaments(b["slug"], mat["slug"])[:40]:
            try:
                fil = self.filament(b["slug"], mat["slug"], fl["slug"])
            except OfdError:
                continue
            for v in fil["variants"]:
                score = 0
                vn = norm(v["name"])
                if cn and vn == cn:
                    score = 3
                elif cn and (cn in vn or vn in cn):
                    score = 2
                if hx and v["hex"].lower() == hx:
                    score += 2
                if score >= 2 and (best is None or score > best[0]):
                    best = (score, fl, v)
        if not best:
            return None
        score, fl, v = best
        return {"link": {"b": b["slug"], "m": mat["slug"], "f": fl["slug"], "v": v["slug"]},
                "label": f'{b["name"]} · {fl["name"]} · {v["name"]}', "hex": v["hex"], "sure": score >= 3}
