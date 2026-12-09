"""Test: Spulen ohne Zuordnung – automatische Zuordnung nach Material/Farbe, nachträgliches Buchen, externe Spule.
Aufruf: python3 tests/test_druck_zuordnung.py server"""
import os, sys, threading, types
sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else "server")
import printers

ok = err = 0
def check(c, t):
    global ok, err
    print(("  ok    " if c else "  FEHLER ") + t); ok += bool(c); err += not c

class Store:
    def __init__(self, spools):
        self.sp = {s["id"]: dict(s, log=[]) for s in spools}; self.kv = {}; self.lock = threading.RLock(); self.events = []
    def get_spool(self, i): return dict(self.sp[i]) if i in self.sp else None
    def all_spools(self): return [dict(s) for s in self.sp.values()]
    def put_spool(self, s, bump=True, ev=None):
        if ev: self.events.append((s["id"], ev))
        self.sp[s["id"]] = dict(s)
    def setting(self, k, d): return self.kv.get(k, d)
    def set_setting(self, k, v): self.kv[k] = v
    def now_ms(self): return 1.0
    def label_job(self, ref, job): pass

st = Store([
    {"id": "rot", "brand": "Sunlu", "material": "PLA", "colorName": "Rot", "hex": "#d42a2a", "remaining": 800, "net": 1000},
    {"id": "rot2", "brand": "eSun", "material": "PLA+", "colorName": "Rot", "hex": "#d0302a", "remaining": 500, "net": 1000},
    {"id": "gruen", "brand": "Bambu Lab", "material": "PLA Basic", "colorName": "Grün", "hex": "#00ae42", "remaining": 900, "net": 1000},
    {"id": "petg", "brand": "Bambu Lab", "material": "PETG", "colorName": "Schwarz", "hex": "#000000", "remaining": 300, "net": 1000},
])
st.kv["printers"] = [{"id": "k2", "name": "K2 Plus", "type": "creality"}]
hub = printers.Hub(st)
slots = [{"key": "A", "label": "CFS1 A", "type": "PLA", "color": "#00ad40", "loaded": True, "tag": ""},
         {"key": "B", "label": "CFS1 B", "type": "PLA", "color": "#d32b2b", "loaded": True, "tag": ""},
         {"key": "C", "label": "CFS1 C", "type": "PETG", "color": "#ffffff", "loaded": True, "tag": ""}]
hub.conns["k2"] = types.SimpleNamespace(status={"slots": slots})
m = hub.auto_match("k2", slots)
check(m.get("A") == "gruen", f"Grün eindeutig zugeordnet (PLA Basic = PLA): {m}")
check("B" not in m, "zwei rote PLA-Spulen: keine Zuordnung, weil nicht eindeutig")
check("C" not in m, "PETG weiß passt nicht zu schwarzem PETG")

hub.record_job({"id": "k2", "name": "K2 Plus"}, "Teller.gcode", "FINISH", 1000, {"A": 50.0, "B": 85.3, "D": 0.0}, set(), "Länge × Dichte", [], {})
check(st.sp["gruen"]["remaining"] == 850, "Verbrauch auf zugeordnete Spule gebucht")
job = st.kv["jobs"][-1]
check([u["key"] for u in job["usage"]] == ["A", "B"], f"0-g-Zeile fällt weg: {[u['key'] for u in job['usage']]}")
b = job["usage"][1]
check(not b["booked"] and b["type"] == "PLA" and b["color"] == "#d32b2b", "offene Zeile mit Material und Farbe gespeichert")
r = hub.book_line("K2 Plus", job["start"], 1, "rot")
check(r["g"] == 85 and st.sp["rot"]["remaining"] == 715, f"nachträglich gebucht: {r}")
check(hub.assignments("k2").get("B") == "rot", "Slot merkt sich die Spule für den nächsten Druck")
check(st.events[-1][1]["note"] == "nachträglich zugeordnet" and st.events[-1][1]["job"] == "Teller.gcode", "Protokoll-Eintrag mit Druckauftrag")
try:
    hub.book_line("K2 Plus", job["start"], 1, "rot2"); check(False, "doppelt buchen verhindert")
except ValueError:
    check(True, "doppelt buchen verhindert")
check(printers.bambu_global_to_key(254 << 8 | 255) == "ext" and printers.bambu_slot_label("254:255") == "Extern", "X2D externe Spule heißt „Extern“")
print(f"\nErgebnis: {ok} ok, {err} Fehler")
sys.exit(1 if err else 0)
