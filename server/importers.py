"""Import fremder Filament-Datenbanken ins Filamentor-Format.

Erkannte Formate:
  * FilaMan-System: Inventar-Export oder Vollbackup (.jsonl, Header "format": "filaman-backup")
  * FilaMan-System: ältere JSON-Backups ({"metadata": …, "data": {Tabelle: [Zeilen]}})
  * Spoolman-JSON (auch FilaMans Spoolman-API-Plugin und die alte FilaMan-Waage,
    die Spoolman als Datenbank nutzte): Liste von Spulen mit verschachteltem "filament"
  * Filamentor-JSON (eigener Export, Claude-App, ESP32-Version)
"""
import json
import re
from datetime import datetime

FILAMAN_TABLES = {"manufacturers", "colors", "locations", "filaments", "filament_colors", "spools", "spool_events"}
_TABLE_RE = re.compile(rb'"table"\s*:\s*"([a-z_]+)"')


class ImportFormatError(ValueError):
    pass


def _num(v, d=None):
    try:
        f = float(v)
        return f if f == f else d
    except (TypeError, ValueError):
        return d


def _ms(v):
    """ISO-Datum → Millisekunden seit 1970 (0 wenn unbekannt)."""
    if not v:
        return 0
    try:
        return datetime.fromisoformat(str(v).replace("Z", "+00:00")).timestamp() * 1000
    except ValueError:
        return 0


def _date(v):
    return str(v)[:10] if v and re.match(r"^\d{4}-\d{2}-\d{2}", str(v)) else ""


def _hex(v):
    h = str(v or "").strip().lstrip("#")
    return "#" + h[:6].lower() if re.match(r"^[0-9a-fA-F]{6}", h) else "#888888"


def _uid(v):
    """RFID-UID vereinheitlichen: 04a1b2… / 04-A1-… → 04:A1:B2:…"""
    h = re.sub(r"[^0-9a-fA-F]", "", str(v or "")).upper()
    if not h or len(h) % 2:
        return str(v or "").strip().upper()
    return ":".join(h[i:i + 2] for i in range(0, len(h), 2))


def _diam(v):
    d = _num(v, 1.75)
    return f"{d:g}"


def _temp(rng):
    if isinstance(rng, dict):
        lo, hi = rng.get("min") or rng.get("low"), rng.get("max") or rng.get("high")
        if lo and hi:
            return f"{lo:g}–{hi:g} °C" if isinstance(lo, (int, float)) and isinstance(hi, (int, float)) else f"{lo}–{hi} °C"
        if lo or hi:
            return f"{lo or hi} °C"
    if isinstance(rng, (int, float)):
        return f"{rng:g} °C"
    return ""


# ---------- Formaterkennung ----------
def detect_and_convert(raw: bytes, skip_archived=True):
    """Liefert (format_name, spools, info) – spools im Filamentor-Format."""
    text_start = raw.lstrip()[:1]
    first_line = raw.split(b"\n", 1)[0].strip()
    if first_line.startswith(b"{"):
        try:
            head = json.loads(first_line)
        except json.JSONDecodeError:
            head = None
        if isinstance(head, dict) and head.get("format") == "filaman-backup":
            tables = _read_filaman_jsonl(raw)
            return ("FilaMan (" + ("Inventar" if head.get("kind") == "inventory" else "Backup") + ")",) + _from_filaman(tables, skip_archived)
    if text_start not in (b"{", b"["):
        raise ImportFormatError("Datei ist kein JSON/JSONL – bitte den JSON-Export verwenden")
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ImportFormatError("Datei konnte nicht gelesen werden (kein gültiges JSON)")

    if isinstance(data, dict) and isinstance(data.get("data"), dict) and "spools" in data["data"]:
        tables = {t: data["data"].get(t) or [] for t in FILAMAN_TABLES}
        return ("FilaMan (JSON-Backup)",) + _from_filaman(tables, skip_archived)
    if isinstance(data, dict) and isinstance(data.get("items"), list):
        data = data["items"]
    if isinstance(data, list):
        objs = [o for o in data if isinstance(o, dict)]
        if objs and any(isinstance(o.get("filament"), dict) for o in objs):
            return ("Spoolman / FilaMan-Spoolman-API",) + _from_spoolman(objs, skip_archived)
        if objs and any("remaining" in o for o in objs):
            return ("Filamentor", objs, {"skipped": 0})
        if not objs:
            raise ImportFormatError("Die Datei enthält keine Spulen")
    raise ImportFormatError("Format nicht erkannt. Unterstützt: FilaMan-Inventar/Backup, Spoolman-JSON, Filamentor-JSON")


# ---------- FilaMan ----------
def _read_filaman_jsonl(raw: bytes):
    tables = {t: [] for t in FILAMAN_TABLES}
    for line in raw.split(b"\n"):
        line = line.strip()
        if not line:
            continue
        m = _TABLE_RE.search(line[:80])
        if not m or m.group(1).decode() not in FILAMAN_TABLES:
            continue          # Fotos, Druckaufträge usw. gar nicht erst parsen
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(rec.get("row"), dict):
            tables[rec["table"]].append(rec["row"])
    return tables


def _from_filaman(t, skip_archived):
    by = lambda name: {r.get("id"): r for r in t.get(name) or [] if isinstance(r, dict)}
    mans, cols, locs, fils = by("manufacturers"), by("colors"), by("locations"), by("filaments")
    fcols = {}
    for fc in t.get("filament_colors") or []:
        fcols.setdefault(fc.get("filament_id"), []).append(fc)
    events = {}
    for e in t.get("spool_events") or []:
        if e.get("spool_id") is not None and _num(e.get("delta_weight_g")):
            events.setdefault(e["spool_id"], []).append(e)

    out, skipped = [], 0
    for sp in t.get("spools") or []:
        if skip_archived and sp.get("archived_at"):
            skipped += 1
            continue
        f = fils.get(sp.get("filament_id"), {})
        m = mans.get(f.get("manufacturer_id"), {})
        colors = sorted(fcols.get(f.get("id"), []), key=lambda x: x.get("position") or 1)
        cnames, hexv = [], "#888888"
        for i, fc in enumerate(colors):
            c = cols.get(fc.get("color_id"), {})
            cnames.append(fc.get("display_name_override") or c.get("name") or "")
            if i == 0:
                hexv = _hex(c.get("hex_code"))
        material = f.get("material_type") or f.get("type") or "PLA"
        designation = f.get("designation") or ""
        tare = _num(sp.get("empty_spool_weight_g")) or _num(f.get("default_spool_weight_g")) or _num(m.get("empty_spool_weight_g")) or 0
        remaining = _num(sp.get("remaining_weight_g"), 0) or 0
        net = _num(f.get("raw_material_weight_g")) or _num(sp.get("initial_total_weight_g")) or 1000
        if net < remaining:
            net = remaining
        notes = []
        if designation:
            notes.append(f"FilaMan-Filament: {designation}")
        if sp.get("lot_number"):
            notes.append(f"Charge: {sp['lot_number']}")
        if sp.get("rfid_uid_2"):
            notes.append(f"2. Tag: {_uid(sp['rfid_uid_2'])}")
        if sp.get("archived_at"):
            notes.append("In FilaMan archiviert")
        log = [{"t": _ms(e.get("event_at")), "d": round(_num(e.get("delta_weight_g"), 0)), "k": "filaman"}
               for e in sorted(events.get(sp.get("id"), []), key=lambda e: str(e.get("event_at") or ""))][-50:]
        out.append({
            "id": f"fm-{sp.get('id')}",
            "brand": m.get("name") or "",
            "material": str(material),
            "colorName": " / ".join(n for n in cnames if n) or designation,
            "hex": hexv,
            "diameter": _diam(f.get("diameter_mm")),
            "net": round(net),
            "tare": round(tare),
            "remaining": round(remaining),
            "location": (locs.get(sp.get("location_id")) or {}).get("name") or "",
            "temp": _temp(f.get("extruder_temp_range_c")),
            "bedTemp": _temp(f.get("bed_temp_range_c")),
            "price": _num(sp.get("purchase_price")) or _num(f.get("price")) or "",
            "bought": _date(sp.get("purchase_date") or sp.get("stocked_in_at")),
            "nfc": _uid(sp.get("rfid_uid")) if sp.get("rfid_uid") else "",
            "notes": "\n".join(notes),
            "log": log,
        })
    return out, {"skipped": skipped, "filaments": len(fils), "manufacturers": len(mans)}


# ---------- Spoolman ----------
def _extra(extra, keys=("nfc", "tag", "rfid", "uid")):
    if not isinstance(extra, dict):
        return ""
    for k, v in extra.items():
        if any(x in k.lower() for x in keys):
            try:
                v = json.loads(v) if isinstance(v, str) else v
            except json.JSONDecodeError:
                pass
            if v:
                return str(v)
    return ""


def _from_spoolman(objs, skip_archived):
    out, skipped = [], 0
    for sp in objs:
        if skip_archived and sp.get("archived"):
            skipped += 1
            continue
        f = sp.get("filament") if isinstance(sp.get("filament"), dict) else {}
        v = f.get("vendor") if isinstance(f.get("vendor"), dict) else {}
        hexv = f.get("color_hex") or (str(f.get("multi_color_hexes") or "").split(",")[0])
        remaining = _num(sp.get("remaining_weight"))
        net = _num(sp.get("initial_weight")) or _num(f.get("weight")) or 1000
        if remaining is None:
            remaining = max(0, net - (_num(sp.get("used_weight"), 0) or 0))
        notes = [x for x in (str(sp.get("comment") or ""), f"Charge: {sp['lot_nr']}" if sp.get("lot_nr") else "") if x]
        nfc = _extra(sp.get("extra"))
        out.append({
            "id": f"sm-{sp.get('id')}",
            "brand": v.get("name") or "",
            "material": f.get("material") or "PLA",
            "colorName": f.get("name") or "",
            "hex": _hex(hexv),
            "diameter": _diam(f.get("diameter")),
            "net": round(max(net, remaining)),
            "tare": round(_num(sp.get("spool_weight")) or _num(f.get("spool_weight")) or _num(v.get("empty_spool_weight")) or 0),
            "remaining": round(remaining),
            "location": sp.get("location") or "",
            "temp": f"{f['settings_extruder_temp']:g} °C" if isinstance(f.get("settings_extruder_temp"), (int, float)) else "",
            "bedTemp": f"{f['settings_bed_temp']:g} °C" if isinstance(f.get("settings_bed_temp"), (int, float)) else "",
            "price": _num(sp.get("price")) or _num(f.get("price")) or "",
            "bought": _date(sp.get("registered")),
            "nfc": _uid(nfc) if nfc else "",
            "notes": "\n".join(notes),
            "log": [],
        })
    return out, {"skipped": skipped}
