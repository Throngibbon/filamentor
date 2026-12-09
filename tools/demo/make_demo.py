#!/usr/bin/env python3
"""Baut aus der echten Weboberfläche (server/web/index.html) eine Demo, die ohne Server läuft.
Aufruf:  python3 tools/demo/make_demo.py  [Zieldatei]   (Standard: filamentor-demo.html)"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
src = open(os.path.join(ROOT, "server", "web", "index.html"), encoding="utf-8").read()
engine = open(os.path.join(HERE, "demo-engine.js"), encoding="utf-8").read()
panel = open(os.path.join(HERE, "demo-panel.html"), encoding="utf-8").read()

assert src.count("<title>Filamentor</title>") == 1 and src.count("<script>") >= 1 and src.count("location.reload()") == 1
out = src.replace("<title>Filamentor</title>", "<title>Filamentor – Demo</title>")
out = out.replace("<script>", "<script>\n" + engine + "\n</script>\n<script>", 1)   # Demo-Server vor der App laden
out = out.replace("location.reload()", "demoReload()")                              # „Neustart“ ohne Seite neu zu laden
out = out.replace("</body>", panel + "\n</body>", 1)
dst = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "filamentor-demo.html")
with open(dst, "w", encoding="utf-8") as f:
    f.write(out)
print(f"Demo geschrieben: {dst} ({len(out) // 1024} KB)")
