// Einstellungen der Waage: im Flash gespeichert, einstellbar über den Webinstaller (WLAN)
// und über die kleine Einrichtungsseite der Waage (http://<IP-der-Waage>/).
#pragma once
#include <Arduino.h>
#include <WebServer.h>
#include <Preferences.h>
#include "ota.h"

struct Cfg {
  String ssid, pass, server, token, name;
  int rot = TFT_ROTATION;
  bool touchOff = false;        // Touch ganz abschalten (z. B. wenn er defekt ist und von selbst tippt)
} cfg;

extern Preferences prefs;
WebServer web(80);
bool apMode = false;

void loadCfg() {
  cfg.ssid = prefs.getString("ssid", WIFI_SSID);
  cfg.pass = prefs.getString("pass", WIFI_PASS);
  cfg.server = prefs.getString("server", SERVER_URL);
  cfg.token = prefs.getString("token", DEVICE_TOKEN);
  cfg.name = prefs.getString("name", DEVICE_NAME);
  cfg.rot = prefs.getInt("rot", TFT_ROTATION);
  cfg.touchOff = prefs.getBool("toff", false);
  if (cfg.server.endsWith("/")) cfg.server.remove(cfg.server.length() - 1);
}

void saveCfg() {
  prefs.putString("ssid", cfg.ssid);
  prefs.putString("pass", cfg.pass);
  prefs.putString("server", cfg.server);
  prefs.putString("token", cfg.token);
  prefs.putString("name", cfg.name);
  prefs.putInt("rot", cfg.rot);
  prefs.putBool("toff", cfg.touchOff);
  prefs.remove("skin");
}

bool cfgComplete() { return cfg.server.startsWith("http"); }

String htmlEsc(const String &s) {
  String o;
  for (unsigned i = 0; i < s.length(); i++) {
    char c = s[i];
    if (c == '<') o += "&lt;"; else if (c == '>') o += "&gt;"; else if (c == '&') o += "&amp;"; else if (c == '"') o += "&quot;"; else o += c;
  }
  return o;
}

// Zustand für die Seite (aus main.cpp)
extern float weight;
extern bool stable, calibrated, online, nfcOk;
extern int srvCode;
extern uint8_t wifiReason;
String wifiReasonText();
extern String curUid;

String setupPage(const String &note) {
  String h;
  h.reserve(5200);
  h += F("<!DOCTYPE html><html lang=de><head><meta charset=utf-8><meta name=viewport content='width=device-width,initial-scale=1'>"
         "<title>Filamentor-Waage</title><style>"
         "body{margin:0;background:#02070d radial-gradient(circle,#10292b 1px,transparent 1.5px) 0 0/16px 16px;color:#e2f2f3;font:16px/1.5 system-ui,sans-serif}"
         "main{max-width:520px;margin:0 auto;padding:24px 18px}"
         "h1{font:700 26px/1 ui-monospace,Consolas,monospace;letter-spacing:.3em;color:#008c95;text-shadow:0 0 12px rgba(0,140,149,.6);margin:0 0 6px}"
         ".m{color:#86b3b6;font-size:14px}.box{background:rgba(10,30,32,.8);border:1px solid rgba(0,140,149,.25);border-radius:3px;padding:16px;margin:16px 0;"
         "box-shadow:inset 0 0 24px rgba(0,140,149,.05)}"
         "b{font-family:ui-monospace,Consolas,monospace;letter-spacing:.12em;text-transform:uppercase;color:#008c95}"
         "label{display:block;font:600 12px ui-monospace,Consolas,monospace;letter-spacing:.1em;text-transform:uppercase;color:#86b3b6;margin:12px 0 4px}"
         "input,select{width:100%;box-sizing:border-box;min-height:44px;border:1px solid #00565c;background:#061416;color:#e2f2f3;border-radius:2px;padding:8px 10px;font-size:16px}"
         "input:focus,select:focus{outline:1px solid #008c95;box-shadow:0 0 10px rgba(0,140,149,.35)}"
         "button{margin-top:16px;width:100%;min-height:48px;border:1px solid #008c95;border-radius:0;background:rgba(0,140,149,.18);color:#eaf6f7;"
         "font:700 15px ui-monospace,Consolas,monospace;letter-spacing:.14em;text-transform:uppercase;"
         "clip-path:polygon(10px 0,100% 0,100% calc(100% - 10px),calc(100% - 10px) 100%,0 100%,0 10px)}"
         "button:hover{background:rgba(0,140,149,.3)}"
         ".big{font:700 44px/1 ui-monospace,Consolas,monospace;color:#e2f2f3;text-shadow:0 0 14px rgba(0,140,149,.6)}.ok{color:#3cdc8c}.bad{color:#ffaa28}"
         "</style></head><body><main><h1>FILAMENTOR</h1><div class=m>Waage „");
  h += htmlEsc(cfg.name);
  h += F("“ · Firmware ");
  h += FW_VERSION;
  { uint32_t up = millis() / 1000;
    h += F(" · läuft seit ");
    h += up >= 86400 ? String(up / 86400) + " d " : String("");
    h += String(up / 3600 % 24) + " h " + String(up / 60 % 60) + " min · letzter Start: ";
    h += resetReason(); }
  h += F("</div>");
  if (note.length()) { h += F("<div class='box ok'>"); h += htmlEsc(note); h += F("</div>"); }
  h += F("<div class=box><div class=big>");
  h += calibrated ? String(weight, 1) + " g" : String("–");
  h += F("</div><div class=m>");
  h += stable ? "stabil" : "misst …";
  h += F(" · NFC ");
  h += nfcOk ? (curUid.length() ? "Tag " + htmlEsc(curUid) : String("bereit")) : String("<span class=bad>Leser fehlt</span>");
  if (wpsState == 1) h += F(" · <span class=ok>WPS aktiv – WPS-Taste am Router drücken</span>");
  else if (wpsState == -1) h += F(" · <span class=bad>WPS fehlgeschlagen</span>");
  else if (WiFi.status() != WL_CONNECTED && !cfg.ssid.isEmpty())
    h += " · <span class=bad>WLAN „" + htmlEsc(cfg.ssid) + "“: " + (wifiReason ? wifiReasonText() : String("verbindet …")) + "</span>";
  h += F(" · Server ");
  if (online) h += F("<span class=ok>verbunden</span>");
  else if (srvCode == 401) h += F("<span class=bad>lehnt ab – Geräte-Token fehlt oder falsch</span>");
  else if (srvCode > 0) h += "<span class=bad>Fehler " + String(srvCode) + " – Server-Adresse prüfen</span>";
  else h += F("<span class=bad>nicht erreichbar – Adresse/Port prüfen</span>");
  h += F("</div></div><form method=post action=/save class=box>"
         "<div class=m>Die Waage meldet Gewicht und NFC-Tags an deinen Filamentor-Server (NAS).</div>"
         "<label for=server>Server-Adresse</label><input id=server name=server placeholder='http://192.168.1.20:8077' value='");
  h += htmlEsc(cfg.server);
  h += F("'><label for=token>Geräte-Token (wie DEVICE_TOKEN in docker-compose.yml)</label><input id=token name=token value='");
  h += htmlEsc(cfg.token);
  h += F("'><label for=name>Name der Waage</label><input id=name name=name value='");
  h += htmlEsc(cfg.name);
  h += F("'><label for=rot>Display drehen</label><select id=rot name=rot><option value=3");
  if (cfg.rot == 3) h += F(" selected");
  h += F(">normal</option><option value=1");
  if (cfg.rot == 1) h += F(" selected");
  h += F(">um 180° gedreht</option></select><label for=toff>Touch</label><select id=toff name=toff><option value=0");
  if (!cfg.touchOff) h += F(" selected");
  h += F(">an (Tara-Knopf auf dem Display)</option><option value=1");
  if (cfg.touchOff) h += F(" selected");
  h += F(">aus (Touch defekt oder tippt von selbst)</option></select>"
         "<label for=ssid>WLAN-Name</label><input id=ssid name=ssid value='");
  h += htmlEsc(cfg.ssid);
  h += F("' list=nets autocomplete=off><datalist id=nets></datalist>"
         "<button type=button id=scan style='margin-top:8px;min-height:40px;background:transparent'>WLAN-Netze suchen</button>"
         "<script>document.getElementById('scan').onclick=async function(){var b=this;b.textContent='Suche …';"
         "try{var l=await (await fetch('/scan')).json();var d=document.getElementById('nets');d.innerHTML='';"
         "l.forEach(function(n){var o=document.createElement('option');o.value=n.s;o.label=(n.r>-60?'stark':n.r>-75?'mittel':'schwach');d.appendChild(o)});"
         "b.textContent=l.length+' Netze gefunden – ins Feld tippen zum Auswählen';document.getElementById('ssid').focus()}"
         "catch(e){b.textContent='Suche fehlgeschlagen – nochmal versuchen'}}</script>");
  h += cfg.pass.isEmpty() ? F("<label for=pass>WLAN-Passwort (noch keins gespeichert – bitte eintragen)</label>")
                          : F("<label for=pass>WLAN-Passwort (leer lassen = unverändert)</label>");
  h += F("<input id=pass name=pass type=password autocomplete=new-password>"
         "<button>Speichern &amp; neu starten</button></form>"
         "<div class=m>Nach dem Speichern startet die Waage neu. Die Spulen verwaltest du in der Filamentor-App auf dem NAS.</div>"
         "<form method=post action=/wps class=box><b>WLAN per WPS</b><div class=m>Ohne Passwort eintippen: hier tippen und danach "
         "innerhalb von 2 Minuten am Router die WPS-Taste drücken (FRITZ!Box: Taste „Connect/WPS“ kurz drücken).</div>"
         "<button>WPS starten</button></form>"
#if USE_TFT && USE_TOUCH
         "<form method=post action=/touchcal class=box><b>Touch</b><div class=m>Tippt der Tara-Knopf daneben? Hier neu einrichten "
         "und danach dreimal auf das Kreuz auf dem Display tippen.</div>"
         "<button>Touch neu einrichten</button></form>"
#endif
         "<form method=post action=/update enctype=multipart/form-data class=box>"
         "<b>Firmware-Update</b><div class=m>Bequemer geht es in der Filamentor-App unter Einstellungen → Waagen-Firmware. "
         "Hier kannst du eine .bin-Datei auch direkt einspielen (firmware.bin oder die Datei aus dem Webinstaller).</div>"
         "<label for=fw>Firmware-Datei</label><input id=fw name=fw type=file accept=.bin required>"
         "<button>Firmware installieren</button></form>"
         "</main></body></html>");
  return h;
}

void setupWeb() {
  web.on("/", HTTP_GET, [] { web.send(200, "text/html; charset=utf-8", setupPage("")); });
  web.on("/wps", HTTP_POST, [] {
    web.send(200, "text/html; charset=utf-8", setupPage("WPS gestartet: jetzt innerhalb von 2 Minuten am Router die WPS-Taste drücken. "
                                                         "Die Waage verbindet sich dann von selbst – der Hotspot geht dabei aus."));
    delay(300);
    wpsStart();
  });
  web.on("/scan", HTTP_GET, [] {                 // WLAN-Liste für die Auswahl auf der Einrichtungsseite
    int n = WiFi.scanNetworks();
    String j = "[", sent = "\n";
    for (int i = 0; i < n; i++) {
      String s = WiFi.SSID(i);
      if (s.isEmpty() || sent.indexOf("\n" + s + "\n") >= 0) continue;
      sent += s + "\n";
      s.replace("\\", "\\\\"); s.replace("\"", "\\\"");
      j += String(j.length() > 1 ? "," : "") + "{\"s\":\"" + s + "\",\"r\":" + WiFi.RSSI(i) + "}";
    }
    WiFi.scanDelete();
    web.send(200, "application/json", j + "]");
  });
  web.on("/save", HTTP_POST, [] {
    if (web.hasArg("server")) cfg.server = web.arg("server");
    if (web.hasArg("token")) cfg.token = web.arg("token");
    if (web.hasArg("name") && web.arg("name").length()) cfg.name = web.arg("name");
    if (web.hasArg("toff")) cfg.touchOff = web.arg("toff") == "1";
    if (web.hasArg("rot")) {
      int r = web.arg("rot").toInt() == 1 ? 1 : 3;
      if (r != cfg.rot) { prefs.remove("tcal"); prefs.putBool("tskip", false); }   // gedreht: Touch neu einrichten
      cfg.rot = r;
    }
    if (web.hasArg("ssid") && web.arg("ssid").length()) cfg.ssid = web.arg("ssid");
    if (web.hasArg("pass") && web.arg("pass").length()) cfg.pass = web.arg("pass");
    cfg.server.trim();
    if (cfg.server.endsWith("/")) cfg.server.remove(cfg.server.length() - 1);
    saveCfg();
    web.send(200, "text/html; charset=utf-8", setupPage("Gespeichert – die Waage startet neu …"));
    delay(800);
    ESP.restart();
  });
#if USE_TFT && USE_TOUCH
  web.on("/touchcal", HTTP_POST, [] {
    touchCalReq = true;
    web.send(200, "text/html; charset=utf-8", setupPage("Jetzt auf dem Display dreimal auf das Kreuz tippen."));
  });
#endif
  static ota::Upload up("FILAMENTOR-FW:waage:");
  web.on("/update", HTTP_POST, [] {
    if (up.ok) {
      web.send(200, "text/html; charset=utf-8", setupPage("Firmware installiert – die Waage startet neu …"));
      delay(800);
      ESP.restart();
    } else {
      otaShow(-1, "");
      web.send(400, "text/html; charset=utf-8", setupPage("Update fehlgeschlagen: " + up.err));
    }
  }, [] {
    HTTPUpload &u = web.upload();
    if (u.status == UPLOAD_FILE_START) up.start();
    else if (u.status == UPLOAD_FILE_WRITE) up.write(u.buf, u.currentSize);
    else if (u.status == UPLOAD_FILE_END) up.end();
    else if (u.status == UPLOAD_FILE_ABORTED) up.aborted();
  });
  web.onNotFound([] { web.sendHeader("Location", "/"); web.send(302, "text/plain", ""); });
  web.begin();
}
