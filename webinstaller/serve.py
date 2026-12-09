#!/usr/bin/env python3
"""Startet den Filamentor-Webinstaller lokal: http://localhost:8080
Web Serial (Flashen per USB) funktioniert nur über https oder localhost –
deshalb diesen kleinen Server benutzen statt die Datei direkt zu öffnen.
Browser: Chrome oder Edge am Computer (nicht Firefox/Safari, nicht am Handy)."""
import functools, http.server, os, sys, threading, webbrowser

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
here = os.path.dirname(os.path.abspath(__file__))
missing = [f for f in ("filamentor-waage.bin", "filamentor-komplett.bin") if not os.path.exists(os.path.join(here, "firmware", f))]
if missing:
    print("Hinweis: noch nicht gebaut:", ", ".join(missing), "→ zuerst ./build.sh ausführen (oder die Dateien aus GitHub holen)")
Handler = functools.partial(http.server.SimpleHTTPRequestHandler, directory=here)
srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
url = f"http://localhost:{PORT}/"
print(f"Filamentor-Webinstaller läuft: {url}   (Beenden mit Strg+C)")
threading.Timer(0.8, lambda: webbrowser.open(url)).start()
try:
    srv.serve_forever()
except KeyboardInterrupt:
    pass
