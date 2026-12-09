#!/usr/bin/env python3
"""Bettet web/index.html als PROGMEM-String in src/web_index.h ein.
Nach jeder Änderung an web/index.html einmal ausführen:  python3 tools/embed_web.py
"""
from pathlib import Path

root = Path(__file__).resolve().parent.parent
html = (root / "web" / "index.html").read_text(encoding="utf-8")
delim = "FILAMENTOR_HTML"
if f"){delim}\"" in html:
    raise SystemExit("Begrenzer kommt im HTML vor – bitte anderen wählen")
out = (
    "// Automatisch erzeugt aus web/index.html – nicht von Hand bearbeiten.\n"
    "#pragma once\n#include <pgmspace.h>\n"
    f"const char INDEX_HTML[] PROGMEM = R\"{delim}(" + html + f"){delim}\";\n"
)
(root / "src" / "web_index.h").write_text(out, encoding="utf-8")
print(f"src/web_index.h geschrieben ({len(html.encode('utf-8'))} Bytes)")
