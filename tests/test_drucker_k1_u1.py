"""Test: Creality K1 (ohne CFS) und Snapmaker U1 gegen nachgebaute Drucker.
   Aufruf:  python3 -I tests/test_drucker_k1_u1.py server"""
import base64, hashlib, http.server, json, os, socket, struct, subprocess, sys, tempfile, threading, time, urllib.request
SRC = sys.argv[1]
PORT, U1_PORT, K1_PORT = 8120, 8121, 8122
ok = fail = 0
def check(c, t):
    global ok, fail
    print(("  ok   " if c else "  FEHLER ") + t, flush=True); ok += bool(c); fail += (not c)
def api(path, body=None):
    r = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=json.dumps(body).encode() if body is not None else None,
                               method="POST" if body is not None else "GET", headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=10) as x: return x.status, json.loads(x.read())
    except urllib.error.HTTPError as e: return e.code, json.loads(e.read())

# ---------- nachgebauter Snapmaker U1 (Moonraker) ----------
U1 = {"state": "standby", "file": "", "fu": 0.0, "ext": "extruder", "progress": 0.0,
      "meta": {"filament_weights": [0, 12.4, 0, 3.1]}}
RGB = [0xFF6A13, 0x1A1A1A, 0xF2F0E8, 0x00A0E0]
class U1H(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def j(self, o):
        b = json.dumps({"result": o}).encode(); self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        p = self.path
        if p.startswith("/server/info"): return self.j({"klippy_state": "ready"})
        if p.startswith("/printer/objects/list"): return self.j({"objects": ["print_stats", "toolhead", "virtual_sdcard", "filament_detect", "print_task_config", "filament_motion_sensor e0_filament", "filament_motion_sensor e1_filament", "filament_motion_sensor e2_filament", "filament_motion_sensor e3_filament", "extruder", "extruder1", "extruder2", "extruder3", "heater_bed"]})
        if p.startswith("/printer/objects/query"):
            info = [{"VENDOR": "Snapmaker", "MAIN_TYPE": "PLA", "SUB_TYPE": "SnapSpeed", "RGB_1": RGB[i], "CARD_UID": [4, 17 * i, 33, 99]} for i in range(2)] + [{"VENDOR": "NONE", "MAIN_TYPE": "NONE", "CARD_UID": [0, 0, 0, 0]}, {"VENDOR": "NONE", "MAIN_TYPE": "NONE"}]
            ptc = {"filament_vendor": ["Snapmaker", "Snapmaker", "Polymaker", "Generic"], "filament_type": ["PLA", "PLA", "PETG", "PLA"],
                   "filament_sub_type": ["SnapSpeed", "SnapSpeed", "", "Basic"], "filament_color_rgba": ["FF6A13FF", "000000FF", "2F7D4FFF", "FFFFFFFF"]}
            sens = {f"filament_motion_sensor e{i}_filament": {"filament_detected": i < 3} for i in range(4)}
            return self.j({"status": {"print_stats": {"state": U1["state"], "filename": U1["file"], "filament_used": U1["fu"]},
                                      "toolhead": {"extruder": U1["ext"]}, "virtual_sdcard": {"progress": U1["progress"]},
                                      "filament_detect": {"info": info}, "print_task_config": ptc, **sens}})
        if p.startswith("/server/files/metadata"): return self.j(U1["meta"])
        self.send_response(404); self.end_headers()
threading.Thread(target=http.server.ThreadingHTTPServer(("127.0.0.1", U1_PORT), U1H).serve_forever, daemon=True).start()

# ---------- nachgebauter Creality K1 (WebSocket, ohne CFS) ----------
K1 = {"state": 0, "len": 0.0, "file": "", "prog": 0}
def ws_send(c, text):
    b = text.encode(); h = bytes([0x81]) + (bytes([len(b)]) if len(b) < 126 else bytes([126]) + struct.pack(">H", len(b)))
    c.sendall(h + b)
def k1_client(c):
    req = b""
    while b"\r\n\r\n" not in req: req += c.recv(1024)
    key = [l.split(b":", 1)[1].strip() for l in req.split(b"\r\n") if l.lower().startswith(b"sec-websocket-key")][0]
    acc = base64.b64encode(hashlib.sha1(key + b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11").digest()).decode()
    c.sendall(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
               f"Sec-WebSocket-Accept: {acc}\r\nSec-WebSocket-Protocol: wsslicer\r\n\r\n").encode())
    c.settimeout(0.5)
    try:
        while True:
            try: c.recv(4096)          # Anfragen der App (boxsInfo/ReqPrinterPara) – K1 ohne CFS antwortet ohne boxsInfo
            except socket.timeout: pass
            ws_send(c, json.dumps({"model": "K1C", "state": K1["state"], "printFileName": K1["file"], "printProgress": K1["prog"],
                                   "usedMaterialLength": K1["len"]}))
            time.sleep(0.5)
    except OSError: pass
def k1_server():
    s = socket.socket(); s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1); s.bind(("127.0.0.1", K1_PORT)); s.listen()
    while True:
        c, _ = s.accept(); threading.Thread(target=k1_client, args=(c,), daemon=True).start()
threading.Thread(target=k1_server, daemon=True).start()

# Port 9999 ist im Connector fest – für den Test über eine Umgebungsvariable umbiegen
D = tempfile.mkdtemp()
boot = os.path.join(D, "boot.py")
open(boot, "w").write(f"""import sys, runpy
sys.path.insert(0, {SRC!r})
import printers
_orig = printers.MiniWS
class W(_orig):
    def __init__(self, host, port, *a, **k): super().__init__(host, {K1_PORT} if port == 9999 else port, *a, **k)
printers.MiniWS = W
runpy.run_path({os.path.join(SRC, 'app.py')!r}, run_name="__main__")
""")
env = dict(os.environ, DATA_DIR=D, PORT=str(PORT), FILAMENTOR_CHILD="1")
srv = subprocess.Popen([sys.executable, "-u", boot], env=env, stdout=open(os.path.join(D, "log"), "w"), stderr=subprocess.STDOUT)
try:
    for _ in range(50):
        try: api("/api/settings"); break
        except Exception: time.sleep(0.2)
    for sid, mat, rem in (("u1a", "PLA", 900), ("u1b", "PLA", 500), ("k1a", "PETG", 700)):
        api("/api/spools", {"id": sid, "brand": "Test", "material": mat, "colorName": sid, "net": 1000, "tare": 200, "remaining": rem})

    print("== Snapmaker U1")
    c, r = api("/api/printers", {"type": "snapmaker", "name": "U1", "host": f"127.0.0.1:{U1_PORT}"}); u1 = r["id"]
    time.sleep(4)
    p = next(x for x in api("/api/printers")[1] if x["id"] == u1); st = p["status"]
    check(st["connected"] and [s["label"] for s in st["slots"]] == ["Kopf 1", "Kopf 2", "Kopf 3", "Kopf 4"], f"verbunden, 4 Köpfe: {st.get('error')}")
    check(st["slots"][0]["color"] == "#ff6a13" and st["slots"][0]["brand"] == "Snapmaker" and "PLA" in st["slots"][0]["type"], "RFID-Daten der Spule in Kopf 1 (Farbe, Hersteller, Material)")
    check(st["slots"][2]["brand"] == "Polymaker" and st["slots"][2]["type"] == "PETG" and st["slots"][2]["color"] == "#2f7d4f" and st["slots"][2]["loaded"],
          f"Kopf 3 ohne RFID: am Drucker eingestelltes Filament wird angezeigt: {st['slots'][2]}")
    check(not st["slots"][3]["loaded"] and not st["slots"][3]["type"], "leerer Kopf 4 wird erkannt (Filamentsensor)")
    api("/api/printers/assign", {"printer": u1, "slot": "e1", "spool": "u1a"}); api("/api/printers/assign", {"printer": u1, "slot": "e3", "spool": "u1b"})
    U1.update(state="printing", file="Wuerfel_2farbig.gcode", fu=0, ext="extruder1"); time.sleep(4)
    p = next(x for x in api("/api/printers")[1] if x["id"] == u1)
    check(p["status"]["state"] == "RUNNING" and p["status"]["active"] == ["e1"], "Druck läuft, Kopf 2 aktiv")
    for step in range(6):          # 6 × 800 mm auf Kopf 2, dann 2 × 500 mm auf Kopf 4
        U1["fu"] += 800; U1["progress"] = step / 10; time.sleep(3.2)
    U1["ext"] = "extruder3"
    for step in range(2):
        U1["fu"] += 500; time.sleep(3.2)
    U1.update(state="complete", progress=1.0); time.sleep(4)
    jobs = api("/api/jobs")[1]; j = jobs[0] if jobs else {}
    use = {u["slot"]: u["g"] for u in j.get("usage", [])}
    check(j.get("name") == "Wuerfel_2farbig.gcode" and j.get("method") == "G-Code (exakt)", f"Druck erfasst, Methode: {j.get('method')}")
    check(use.get("Kopf 2") == 12.4 and use.get("Kopf 4") == 3.1, f"exakte Gewichte pro Kopf: {use}")
    sp = {s["id"]: s["remaining"] for s in api("/api/spools")[1]}
    check(sp["u1a"] == 888 and sp["u1b"] == 497, f"abgezogen: {sp['u1a']} / {sp['u1b']} g (erwartet 888 / 497)")
    time.sleep(4); check(len(api("/api/jobs")[1]) == 1, "Druck wird nicht doppelt gebucht")
    # abgebrochener Druck: Messung über Länge
    U1.update(state="standby"); time.sleep(3.5)
    U1.update(state="printing", file="Test_Abbruch.gcode", fu=0, ext="extruder1"); time.sleep(3.5)
    U1["fu"] += 2000; time.sleep(3.5)
    U1["state"] = "cancelled"; time.sleep(4)
    j = api("/api/jobs")[1][0]
    g = j["usage"][0]["g"] if j["usage"] else 0
    check(j["state"] == "Abgebrochen" and j["method"] == "Länge × Dichte" and 5.5 < g < 6.5, f"abgebrochener Druck über Länge × Dichte: {g} g (2 m PLA ≈ 6 g)")

    print("== Creality K1C ohne CFS")
    c, r = api("/api/printers", {"type": "creality", "name": "K1C", "host": "127.0.0.1"}); k1 = r["id"]
    time.sleep(3)
    p = next(x for x in api("/api/printers")[1] if x["id"] == k1); st = p["status"]
    check(st["connected"] and [s["key"] for s in st["slots"]] == ["ext"] and st["slots"][0]["label"] == "Spulenhalter", f"verbunden, Slot „Spulenhalter“: {st.get('error')}")
    check(st.get("note") == "K1C", "Modell wird erkannt (K1C)")
    api("/api/printers/assign", {"printer": k1, "slot": "ext", "spool": "k1a"})
    K1.update(state=1, file="/usr/data/printer_data/gcodes/Halter.gcode", len=0); time.sleep(2)
    for _ in range(4): K1["len"] += 1500; time.sleep(1)
    K1["state"] = 2; time.sleep(2.5)
    j = api("/api/jobs")[1][0]
    g = j["usage"][0]["g"] if j["usage"] else 0
    check(j["printer"] == "K1C" and j["usage"][0]["slot"] == "Spulenhalter" and 17 < g < 19, f"6 m PETG vom Spulenhalter: {g} g")
    sp = {s["id"]: s["remaining"] for s in api("/api/spools")[1]}
    check(sp["k1a"] == 682, f"Spule abgezogen: {sp['k1a']} g (erwartet 682)")
finally:
    srv.kill()
print(f"\nErgebnis: {ok} ok, {fail} Fehler   (Log: {D}/log)")
sys.exit(1 if fail else 0)
