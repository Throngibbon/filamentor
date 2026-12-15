"""Test: Düsen je Drucker und Düse je Slot (1.7.4) – Hub und HTTP-API mit Passwort.
Aufruf: python3 tests/test_duesen.py server"""
import base64, json, os, subprocess, sys, tempfile, threading, time, urllib.request, urllib.error
SRC = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "server")
sys.path.insert(0, SRC)
import printers

ok = err = 0
def check(c, t):
    global ok, err
    print(("  ok    " if c else "  FEHLER ") + t); ok += bool(c); err += not c

# ---------- Hub ----------
class Store:
    def __init__(self): self.kv = {}; self.lock = threading.RLock(); self.sp = {}
    def get_spool(self, i): return self.sp.get(i)
    def all_spools(self): return list(self.sp.values())
    def put_spool(self, s, bump=True, ev=None): self.sp[s["id"]] = s
    def setting(self, k, d): return self.kv.get(k, d)
    def set_setting(self, k, v): self.kv[k] = v
st = Store()
st.kv["printers"] = [{"id": "u1", "name": "Snapmaker U1", "type": "snapmaker"}, {"id": "x2", "name": "X2D", "type": "bambu"}]
hub = printers.Hub(st)
ov = {p["id"]: p for p in hub.overview()}
check([n["name"] for n in ov["u1"]["nozzles"]] == ["Kopf 1", "Kopf 2", "Kopf 3", "Kopf 4"], "Snapmaker: vier Köpfe als Standard")
check(len(ov["x2"]["nozzles"]) == 1 and ov["x2"]["nozzles"][0]["material"] == "gehärtet", "Bambu: eine gehärtete Düse als Standard")
cl = printers.clean_nozzles([{"name": "links", "diameter": "0,4", "material": "gehärtet"}, {"name": "rechts", "diameter": 0.6, "material": "Gold"},
                             {"name": "", "diameter": 0.4}, {"name": "zu groß", "diameter": 5}, "quatsch"])
check([(n["name"], n["diameter"], n["material"]) for n in cl] == [("links", 0.4, "gehärtet"), ("rechts", 0.6, "")], f"Eingaben werden geprüft: {cl}")
check(len({n["id"] for n in cl}) == 2, "Düsen bekommen eindeutige IDs")
hub.start = lambda cfg: None          # keine echte Verbindung zum Drucker
hub.save_config({"id": "x2", "name": "X2D", "type": "bambu", "nozzles": [{"id": "L", "name": "links", "diameter": 0.4, "material": ""}, {"id": "R", "name": "rechts", "diameter": 0.4, "material": ""}]})
hub.set_nozzle("x2", "A0", "R")
check(hub.slot_nozzles("x2") == {"A0": "R"}, "Slot merkt sich die Düse")
try:
    hub.set_nozzle("x2", "A0", "gibtsnicht"); check(False, "unbekannte Düse abgelehnt")
except ValueError:
    check(True, "unbekannte Düse abgelehnt")
hub.save_config({"id": "x2", "name": "X2D Werkstatt", "type": "bambu"})
check(len(hub.nozzles(next(p for p in hub.configs() if p["id"] == "x2"))) == 2, "Speichern ohne Düsenliste behält die Düsen")
hub.save_config({"id": "x2", "name": "X2D", "type": "bambu", "nozzles": [{"id": "L", "name": "links", "diameter": 0.4, "material": ""}]})
check(hub.slot_nozzles("x2") == {}, "gelöschte Düse wird aus den Slots entfernt")
hub.set_nozzle("x2", "A1", "L"); hub.delete("x2")
check("x2" not in (st.kv.get("slotNozzles") or {}), "Drucker löschen entfernt die Düsen-Zuordnung")

# ---------- HTTP mit APP_PASSWORD ----------
D = tempfile.mkdtemp(); PORT = 8191
env = dict(os.environ, DATA_DIR=D, PORT=str(PORT), APP_PASSWORD="pw", DEVICE_TOKEN="tok")
env.pop("FILAMENTOR_ENTRY", None); env.pop("FILAMENTOR_CHILD", None)
srv = subprocess.Popen([sys.executable, "-u", os.path.join(SRC, "app.py")], env=env, stdout=open(os.path.join(D, "log"), "w"), stderr=subprocess.STDOUT)
AUTH = "Basic " + base64.b64encode(b"wandleser:pw").decode()
def req(path, body=None, auth=True):
    r = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", **({"Authorization": AUTH} if auth else {})})
    try:
        with urllib.request.urlopen(r, timeout=5) as x: return x.status, json.loads(x.read() or b"{}")
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"{}")
    except OSError: return 0, {}
try:
    for _ in range(80):
        if req("/api/settings")[0] == 200: break
        time.sleep(0.25)
    check(req("/api/spools", auth=False)[0] == 401, "ohne Passwort: 401")
    c, r = req("/api/printers", {"type": "creality", "name": "K2 Plus", "host": "127.0.0.9", "enabled": False,
                                 "nozzles": [{"name": "Düse", "diameter": 0.4, "material": "gehärtet"}, {"name": "Zweitdüse", "diameter": 0.6}]})
    pid = r.get("id"); check(c == 200 and pid, "Drucker mit zwei Düsen angelegt")
    c, s = req("/api/spools", {"id": "sp1", "brand": "Sunlu", "material": "PLA", "remaining": 900, "net": 1000, "nfc": "04:AA:BB:CC:DD:EE:01"})
    p = next(x for x in req("/api/printers")[1] if x["id"] == pid)
    n2 = p["nozzles"][1]["id"]
    check([n["name"] for n in p["nozzles"]] == ["Düse", "Zweitdüse"], "Düsen in /api/printers")
    c, r = req("/api/printers/assign", {"printer": pid, "slot": "ext", "spool": "sp1", "nozzle": n2})
    p = next(x for x in req("/api/printers")[1] if x["id"] == pid)
    check(c == 200 and p["assign"].get("ext") == "sp1" and p["nozzleOf"].get("ext") == n2, f"Zuweisung mit Düse gespeichert: {p['nozzleOf']}")
    c, r = req("/api/printers/assign", {"printer": pid, "slot": "ext", "spool": "sp1", "nozzle": "falsch"})
    check(c == 400, "falsche Düse bei Zuweisung: 400")
    c, r = req("/api/printers/assign", {"printer": pid, "slot": "ext", "spool": "sp1"})
    p = next(x for x in req("/api/printers")[1] if x["id"] == pid)
    check(p["nozzleOf"].get("ext") == n2, "Zuweisung ohne Düse lässt die Düse stehen (alte Clients)")
    c, r = req("/api/printers/nozzle", {"printer": pid, "slot": "ext", "nozzle": ""})
    p = next(x for x in req("/api/printers")[1] if x["id"] == pid)
    check(c == 200 and "ext" not in p["nozzleOf"], "Düse am Slot entfernen")
finally:
    srv.terminate(); srv.wait(5)
print(f"\nErgebnis: {ok} ok, {err} Fehler")
sys.exit(1 if err else 0)
