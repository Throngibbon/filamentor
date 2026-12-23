"""Tests für den Etikettendruck (Brother QL-800, Rasterbefehle) – ohne echten Drucker.
Aufruf: python3 tests/test_etiketten.py server"""
import base64
import os
import struct
import sys
import tempfile

sys.path.insert(0, os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else "server"))
import labelprint as L  # noqa: E402

ok = bad = 0


def check(name, cond):
    global ok, bad
    print(("  ok   " if cond else "  FEHL ") + name)
    ok += bool(cond)
    bad += not cond


pw, ph = L.dots_for("62x29")
check("62×29: 696 × 271 Punkte", (pw, ph) == (696, 271))
check("Endlos 62 mm, 50 mm lang: 591 Zeilen", L.dots_for("62", 50) == (696, 591))
rb = (pw + 7) // 8
bits = bytearray(rb * ph)
bits[0] = 0x80                                   # oberste Zeile, Punkt ganz links
job = L.build_job("62x29", bytes(bits), pw, ph, 2)
check("Puffer leeren + Initialisieren", job.startswith(b"\x00" * 400 + b"\x1b\x40"))
check("Rastermodus", b"\x1b\x69\x61\x01" in job)
i = job.index(b"\x1b\x69\x7a")
check("Druckinfo: Einzeletikett 62 × 29, 271 Zeilen", job[i + 4:i + 7] == bytes([0x0B, 62, 29]) and struct.unpack("<L", job[i + 7:i + 11])[0] == 271)
check("2 Seiten × 271 Rasterzeilen", job.count(b"g\x00\x5a") == 542)
check("Seitenwechsel und Ende", job.count(b"\x0c") >= 1 and job.endswith(b"\x1a"))
first = job.index(b"g\x00\x5a") + 3
line = job[first:first + 90]
b = 12 + (pw - 1)                                 # gespiegelt, 12 Punkte Rand
check("Punkt gespiegelt an richtiger Stelle", line[b >> 3] == (0x80 >> (b & 7)) and sum(1 for v in line if v) == 1)
try:
    L.build_job("62x29", bytes(bits), pw, ph + 1)
    check("falsche Bildgröße wird abgelehnt", False)
except L.LabelError:
    check("falsche Bildgröße wird abgelehnt", True)
jobE = L.build_job("62", bytes(rb * 200), pw, 200, 1, 200 / 300 * 25.4)
j = jobE.index(b"\x1b\x69\x7a")
check("Endlos: Medientyp 0x0A, Länge 0, Vorschub 35", jobE[j + 4:j + 7] == bytes([0x0A, 62, 0]) and b"\x1b\x69\x64\x23\x00" in jobE)
st = L.parse_status(bytes([0x80, 0x20, 0x42, 0x30, 0x38, 0x30, 0, 0, 0, 0x10, 62, 0x0B, 0, 0, 0, 0, 0, 29, 0, 0] + [0] * 12))
check("Status: Deckel offen erkannt", "Deckel offen" in st["errors"] and st["mediaWidth"] == 62 and st["mediaLength"] == 29)
check("Rolle passt zu 62×29", L.roll_matches(st, "62x29") is True and L.roll_matches(st, "62") is False)
with tempfile.TemporaryDirectory() as d:
    dev = os.path.join(d, "lp0")
    open(dev, "wb").close()
    r = L.print_label(dev, "62x29", base64.b64encode(bytes(bits)).decode(), pw, ph, 1)
    data = open(dev, "rb").read()
    check("Auftrag landet im Gerät", r["ok"] and data.endswith(b"\x1a") and b"\x1b\x69\x7a" in data)
check("fehlendes Gerät → verständliche Meldung", not L.status("/dev/gibt-es-nicht")["found"])

# Druck-Brücke (Drucker am PC)
B = L.Bridge()
check("Brücke anfangs nicht verbunden", not B.status()["ok"])
r = B.submit("62x29", base64.b64encode(bytes(bits)).decode(), pw, ph, 1)
check("Auftrag in der Warteschlange", B.job(r["queued"])["state"] == "wait")
j = B.next({"pc": "BUERO-PC", "printer": "Brother QL-800"})
check("Brücke holt Auftrag ab (RAW-Daten)", j and base64.b64decode(j["data"]).endswith(b"\x1a") and B.job(j["id"])["state"] == "printing")
check("Brücke danach verbunden", B.status()["ok"] and "BUERO-PC" in B.status()["msg"])
check("kein zweiter Auftrag", B.next() is None)
B.done(j["id"], True)
check("Auftrag erledigt", B.job(j["id"])["state"] == "done")
r2 = B.submit("62x29", base64.b64encode(bytes(bits)).decode(), pw, ph, 1)
B.jobs[r2["queued"]]["created"] -= 999
check("nicht abgeholter Auftrag läuft ab", B.job(r2["queued"])["state"] == "error")
import zipfile, io  # noqa: E402
z = zipfile.ZipFile(io.BytesIO(L.bridge_zip("http://192.168.178.92:8077", "geheim")))
ps = z.read("Filamentor-Druckbruecke/filamentor-druckbruecke.ps1").decode("utf-8")
check("Paket mit eingetragener Adresse und Token", "'http://192.168.178.92:8077'" in ps and "'geheim'" in ps and "%%" not in ps)
print(f"\nErgebnis: {ok} ok, {bad} Fehler")
sys.exit(1 if bad else 0)
