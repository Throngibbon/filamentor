"""Test: NFC-Wandleser in der App (1.11) – Meldung, Scans, Zuweisung mit Verlauf, Entfernen.
Aufruf: python3 tests/test_wandleser.py server"""
import base64, json, os, subprocess, sys, tempfile, time, urllib.request, urllib.error
SRC = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "server")

ok = err = 0
def check(c, t):
    global ok, err
    print(("  ok    " if c else "  FEHLER ") + t); ok += bool(c); err += not c

D = tempfile.mkdtemp(); PORT = 8193
env = dict(os.environ, DATA_DIR=D, PORT=str(PORT), APP_PASSWORD="pw", DEVICE_TOKEN="tok")
env.pop("FILAMENTOR_ENTRY", None); env.pop("FILAMENTOR_CHILD", None)
def start():
    return subprocess.Popen([sys.executable, "-u", os.path.join(SRC, "app.py")], env=env,
                            stdout=open(os.path.join(D, "log"), "a"), stderr=subprocess.STDOUT)
AUTH = "Basic " + base64.b64encode(b"wandleser:pw").decode()
def req(path, body=None, auth=True):
    r = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=None if body is None else json.dumps(body).encode(),
                               headers={"Content-Type": "application/json", **({"Authorization": AUTH} if auth else {})})
    try:
        with urllib.request.urlopen(r, timeout=5) as x: return x.status, json.loads(x.read() or b"{}")
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read() or b"{}")
    except OSError: return 0, {}
def wait():
    for _ in range(80):
        if req("/api/settings")[0] == 200: return True
        time.sleep(0.25)

srv = start()
try:
    wait()
    check(req("/api/readers/report", {"id": "wandleser"}, auth=False)[0] == 401, "ohne Passwort: 401")
    check(req("/api/readers")[1] == [], "zu Beginn kein Wandleser")
    c, r = req("/api/readers/report", {"id": "wandleser", "name": "Werkstatt", "version": "1.1.0", "nfc": True})
    rd = req("/api/readers")[1]
    check(c == 200 and len(rd) == 1 and rd[0]["online"] and rd[0]["nfc"] and rd[0]["name"] == "Werkstatt", f"Meldung erscheint: {rd}")
    c, r = req("/api/readers/report", {"id": "../böse id", "name": "x" * 99})
    check(c == 200 and r["id"] == "bseid" and len(next(x for x in req("/api/readers")[1] if x["id"] == "bseid")["name"]) == 40,
          "Kennung und Name werden bereinigt")
    req("/api/readers/delete", {"id": "bseid"})

    req("/api/spools", {"id": "sp1", "brand": "Polymaker", "material": "PETG", "remaining": 640, "net": 1000,
                        "hex": "#ff5a1f", "nfc": "04:AA:BB:CC:DD:EE:01"})
    c, r = req("/api/readers/scan", {"reader": "wandleser", "uid": "04:AA:BB:CC:DD:EE:01", "spool": "sp1"})
    check(c == 200 and r["known"], "Scan einer bekannten Spule")
    c, r = req("/api/readers/scan", {"reader": "wandleser", "uid": "04:99:99:99:99:99:99", "spool": ""})
    check(c == 200 and not r["known"], "Scan eines unbekannten Tags")

    c, r = req("/api/printers", {"type": "creality", "name": "K2 Plus", "host": "127.0.0.9", "enabled": False,
                                 "nozzles": [{"name": "Düse", "diameter": 0.4}, {"name": "Zweitdüse", "diameter": 0.6}]})
    pid = r["id"]
    n2 = next(x for x in req("/api/printers")[1] if x["id"] == pid)["nozzles"][1]["id"]
    c, _ = req("/api/printers/assign", {"printer": pid, "slot": "ext", "spool": "sp1", "nozzle": n2, "reader": "wandleser"})
    log = req("/api/readers")[1][0]["log"]
    check(c == 200 and [e["k"] for e in log] == ["assign", "scan", "scan"], f"Verlauf: neuestes zuerst {[e['k'] for e in log]}")
    a = log[0]
    check(a["printer"] == "K2 Plus" and a["nozzle"] == "Zweitdüse · 0.6 mm" and a["spool"] == "sp1" and "PETG" in a["name"],
          f"Zuweisung mit Drucker, Düse und Spule: {a}")
    check(log[1]["uid"] == "04:99:99:99:99:99:99" and not log[1]["spool"], "unbekannter Tag im Verlauf")
    c, _ = req("/api/printers/assign", {"printer": pid, "slot": "ext", "spool": "sp1"})
    check(c == 200 and len(req("/api/readers")[1][0]["log"]) == 3, "Zuweisung aus der App erscheint nicht beim Wandleser")
    for i in range(40):
        req("/api/readers/scan", {"reader": "wandleser", "uid": f"04:{i:02X}", "spool": ""})
    check(len(req("/api/readers")[1][0]["log"]) == 30, "höchstens 30 Ereignisse je Wandleser")

    srv.terminate(); srv.wait(5); srv = start(); wait()
    rd = req("/api/readers")[1]
    check(len(rd) == 1 and rd[0]["name"] == "Werkstatt" and len(rd[0]["log"]) == 30, f"bleibt nach Neustart erhalten: {[(x['id'], len(x['log'])) for x in rd]}")
    check(req("/api/readers/delete", {"id": "wandleser"})[0] == 200 and req("/api/readers")[1] == [], "Wandleser entfernen")
    check(req("/api/readers/delete", {"id": "wandleser"})[0] == 404, "Entfernen eines unbekannten: 404")
finally:
    srv.terminate(); srv.wait(5)
print(f"\nErgebnis: {ok} ok, {err} Fehler")
sys.exit(1 if err else 0)
