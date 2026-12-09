// Simulation der Filamentor-Waage (NAS-Firmware) gegen den echten Server
#include "main.cpp"
#include <unistd.h>
#include <string>
float sim_grams = 0, sim_noise = 0.15f;
SimTag sim_tag;
void sim_on_delay(unsigned long ms) { sim_ms += ms; }
static int fails = 0, passes = 0;
#define CHECK(c, msg) do { if (c) { passes++; printf("  OK    %s\n", msg); } else { fails++; printf("  FEHLER %s\n", msg); } } while (0)
static void run(unsigned long ms, bool realtime = true) {
  uint64_t end = sim_ms + ms;
  while (sim_ms < end) { loop(); sim_ms += 10; if (realtime) usleep(10000); }
}
static String api(const char* method, const char* path, const char* body = "") {
  HTTPClient h; h.begin(String("http://127.0.0.1:8111") + path); h.addHeader("Content-Type", "application/json");
  int c = h.sendRequest(method, String(body)); String r = h.getString(); if (c != 200) printf("  (API %s -> %d %s)\n", path, c, r.c_str()); return r;
}
static String field(const String& json, const char* path) {   // kleiner Helfer: Wert aus JSON lesen
  JsonDocument d; deserializeJson(d, json); JsonVariant v = d.as<JsonVariant>();
  String p = path; int a = 0;
  while (a >= 0) { int b = p.indexOf('.', a); String k = b < 0 ? p.substring(a) : p.substring(a, b);
    if (k.length() && isdigit((unsigned char)k[0])) v = v[k.toInt()]; else v = v[k.c_str()]; a = b < 0 ? -1 : b + 1; }
  String out; if (v.is<const char*>()) out = v.as<const char*>(); else serializeJson(v, out); return out;
}
static void shot(const char* name) {
  char fn[128]; snprintf(fn, sizeof fn, "shots/%s.ppm", name);
  FILE* f = fopen(fn, "wb"); fprintf(f, "P6 240 320 255\n"); uint16_t* b = tft.getBuffer();
  for (int i = 0; i < 240 * 320; i++) { uint16_t c = b[i]; uint8_t px[3] = {(uint8_t)((c >> 8) & 0xF8), (uint8_t)((c >> 3) & 0xFC), (uint8_t)((c << 3) & 0xF8)}; fwrite(px, 1, 3, f); }
  fclose(f);
}
static void blankTag(uint8_t last) {
  memset(sim_tag.mem, 0, sizeof sim_tag.mem);
  uint8_t cc[4] = {0xE1, 0x10, 0x3E, 0x00}; memcpy(sim_tag.mem + 12, cc, 4);
  sim_tag.mem[16] = 0x03; sim_tag.mem[17] = 0x00; sim_tag.mem[18] = 0xFE;
  sim_tag.uid[6] = last;
}
// Touch-Steuerung für die Tests
static int tapX = -1, tapY = -1; static uint64_t tapUntil = 0; static int calShots = 0;
static bool touchProvider(int& sx, int& sy) {
  if (calTx >= 0) {                                     // Einrichtung: im Wechsel 300 ms drücken, 300 ms loslassen
    if ((sim_ms / 300) % 2 == 0) { sx = calTx; sy = calTy; if (calShots++ == 2) shot("9_touch_einrichten"); return true; }
    return false;
  }
  if (sim_ms < tapUntil) { sx = tapX; sy = tapY; return true; }
  return false;
}
static void tap(int x, int y, unsigned long holdMs = 150) { tapX = x; tapY = y; tapUntil = sim_ms + holdMs; }
int main() {
  Serial.quiet = true; srand(7); setvbuf(stdout, nullptr, _IONBF, 0);
  simTouch.provider = touchProvider;
  printf("== Start (Splash, WLAN, Leser, Touch einrichten)\n");
  setup(); run(1200); shot("0_start");
  CHECK(touchOk && tcal.valid, "Touch erkannt und beim ersten Start eingerichtet (3 Kreuze)");
  CHECK(tcal.swap == 1, "vertauschte Touch-Achsen selbst erkannt");
  { int sx, sy; TS_Point p = ts.getPoint(); (void)p; tapX = 250; tapY = 180; tapUntil = sim_ms + 50;
    int16_t rx, ry; rawTouch(rx, ry); toScreen(rx, ry, sx, sy); tapUntil = 0;
    CHECK(abs(sx - 250) < 8 && abs(sy - 180) < 8, (String("Touchpunkt (250,180) -> (") + sx + "," + sy + ")").c_str()); }
  CHECK(nfcOk, "NFC-Leser erkannt");
  run(1500);
  CHECK(online, "Waage meldet sich beim Server (Token akzeptiert)");

  printf("== Tara und Kalibrieren über den Server\n");
  sim_grams = 0; api("POST", "/api/tare", "{}"); run(1500);
  sim_grams = 1000; run(600); api("POST", "/api/calibrate", "{\"grams\":1000}"); run(2500);
  CHECK(calibrated, "Kalibrierung übernommen");
  CHECK(fabsf(weight - 1000) < 2, (String("1000 g Referenz -> ") + String(weight, 1) + " g").c_str());
  sim_grams = 0; run(1500);
  CHECK(fabsf(weight) < 2, (String("leer -> ") + String(weight, 1) + " g").c_str());
  CHECK(field(api("GET", "/api/scale"), "cal") == "true", "Server sieht 'kalibriert'");

  printf("== Spule anlegen, Tag beschreiben\n");
  api("POST", "/api/spools", "{\"id\":\"w\",\"brand\":\"Bambu Lab\",\"material\":\"PLA\",\"colorName\":\"Jade White\",\"hex\":\"#f2f2ec\",\"net\":1000,\"tare\":250,\"remaining\":800}");
  blankTag(0x01); sim_tag.present = true; run(800);
  api("POST", "/api/nfc/write", "{\"id\":\"w\"}"); run(2500);
  CHECK(sim_tag.writes > 0, "NDEF auf den Tag geschrieben");
  String sp = api("GET", "/api/spools");
  CHECK(field(sp, "0.nfc") == "04:AA:BB:CC:DD:EE:01", (String("Server hat Tag-UID gespeichert: ") + field(sp, "0.nfc")).c_str());
  sim_tag.present = false;

  printf("== Anderer Tag mit derselben NDEF-ID (liest Speicher statt UID), erster Leseversuch scheitert\n");
  sim_tag.uid[6] = 0x77; sim_tag.flaky = true; sim_tag.present = true; run(1500);
  CHECK(tagPayloadId == "w", (String("Spulen-ID aus NDEF gelesen (nach Wiederholung): '") + tagPayloadId + "'").c_str());
  CHECK(field(api("GET", "/api/scale"), "spool") == "w", "Server ordnet über die NDEF-ID zu");
  sim_tag.present = false; run(2000);
  sim_tag.uid[6] = 0x01;

  printf("== Lese-Feld: scannen, wegnehmen, dann auflegen\n");
  // den gemerkten Tag von eben verfallen lassen
  run(61000, false);
  CHECK(curUid.isEmpty(), "gemerkter Tag verfällt nach 60 s ohne Auflegen");
  sim_tag.present = true; run(700); shot("1_gescannt");
  CHECK(curUid == "04:AA:BB:CC:DD:EE:01", "Tag am Emblem erkannt");
  sim_tag.present = false; run(3000);
  CHECK(curUid == "04:AA:BB:CC:DD:EE:01", "Tag bleibt nach dem Wegnehmen gemerkt");
  sim_grams = 1012; run(4500); shot("2_gebucht");
  sp = api("GET", "/api/spools");
  CHECK(field(sp, "0.remaining") == "762", (String("automatisch gebucht: Rest ") + field(sp, "0.remaining") + " g (erwartet 762)").c_str());
  run(3000);
  sp = api("GET", "/api/spools");
  CHECK(field(sp, "0.log").indexOf("waage") >= 0 && field(sp, "0.remaining") == "762", "nicht doppelt gebucht");
  sim_grams = 0; run(2500); shot("3_leer");
  CHECK(curUid.isEmpty(), "nach dem Abnehmen ist der Tag vergessen");

  printf("== Unbekannter Tag\n");
  sim_tag.uid[6] = 0x42; blankTag(0x42); sim_tag.present = true; run(1200); shot("4_unbekannt");
  CHECK(field(api("GET", "/api/scale"), "spool") == "", "Server meldet keine Spule");
  CHECK(field(api("GET", "/api/scale"), "uid") == "04:AA:BB:CC:DD:EE:42", "UID kommt beim Server an");
  sim_tag.present = false; run(61000, false);

  printf("== Langer Name, Umlaute\n");
  api("POST", "/api/spools", "{\"id\":\"lang\",\"brand\":\"Recycling Fabrik Hamburg\",\"material\":\"PETG\",\"colorName\":\"Kräftiges Grün – Edition Übergröße\",\"hex\":\"#2e9e48\",\"net\":1000,\"tare\":180,\"remaining\":96,\"nfc\":\"04:AA:BB:CC:DD:EE:05\"}");
  sim_tag.uid[6] = 0x05; sim_tag.present = true; run(1200); shot("5_lang");
  sim_tag.present = false;

  printf("== Webinstaller: Improv-WLAN über USB\n");
  {
    auto pkt = [](uint8_t type, const std::string& data) {
      std::string p = "IMPROV"; p += (char)1; p += (char)type; p += (char)data.size(); p += data;
      uint8_t sum = 0; for (char c : p) sum += (uint8_t)c; p += (char)sum; return p;
    };
    auto rpc = [&](uint8_t cmd, const std::string& pl) { std::string d; d += (char)cmd; d += (char)pl.size(); d += pl; return pkt(3, d); };
    auto has = [](const std::string& hay, uint8_t type, const std::string& needle) {
      size_t i = 0; while ((i = hay.find("IMPROV", i)) != std::string::npos) {
        if (i + 9 <= hay.size() && (uint8_t)hay[i + 7] == type) { size_t l = (uint8_t)hay[i + 8]; std::string d = hay.substr(i + 9, l);
          uint8_t sum = 0; for (size_t k = i; k < i + 9 + l; k++) sum += (uint8_t)hay[k];
          if (i + 9 + l < hay.size() && sum == (uint8_t)hay[i + 9 + l] && d.find(needle) != std::string::npos) return true; }
        i++; }
      return false; };
    Serial.out.clear(); Serial.in = "Muell" + rpc(3, ""); run(30, false);
    CHECK(has(Serial.out, 4, "Filamentor") && has(Serial.out, 4, FW_VERSION), "Geräteinfo (Name + Version) an den Installer");
    Serial.out.clear(); Serial.in = rpc(4, ""); run(30, false);
    CHECK(has(Serial.out, 4, "Heimnetz") && has(Serial.out, 4, "Nachbar"), "WLAN-Liste gesendet");
    std::string bad = rpc(3, ""); bad.back() ^= 0x55;
    Serial.out.clear(); Serial.in = bad; run(30, false);
    CHECK(has(Serial.out, 2, std::string(1, (char)1)), "kaputte Prüfsumme wird abgewiesen");
    Serial.out.clear(); Serial.in = rpc(1, std::string(1, (char)8) + "Heimnetz" + std::string(1, (char)5) + "falsch"); run(30, false);
    CHECK(has(Serial.out, 2, std::string(1, (char)3)), "falsches WLAN-Passwort -> Fehler 'kann nicht verbinden'");
    Serial.out.clear(); Serial.in = rpc(1, std::string(1, (char)8) + "Heimnetz" + std::string(1, (char)9) + "geheim123"); run(30, false);
    CHECK(has(Serial.out, 1, std::string(1, (char)4)) && has(Serial.out, 4, "http://192.168.1.77/"), "WLAN eingerichtet, Installer bekommt Adresse der Einrichtungsseite");
    CHECK(prefs.getString("ssid", "") == "Heimnetz" && prefs.getString("pass", "") == "geheim123", "WLAN-Daten im Flash gespeichert");
  }

  printf("== Einrichtungsseite der Waage\n");
  web.request(HTTP_GET, "/");
  CHECK(web.lastBody.find("FILAMENTOR") != std::string::npos && web.lastBody.find("127.0.0.1:8111") != std::string::npos, "Seite zeigt Server-Adresse");
  cfg.name = "<b>x"; web.request(HTTP_GET, "/");
  CHECK(web.lastBody.find("<b>x") == std::string::npos, "Eingaben werden HTML-sicher ausgegeben");
  cfg.name = "waage";

  printf("== Tara-Knopf auf dem Display\n");
  {
    sim_grams = 0; run(800);
    sim_grams = 37.5f; run(1500);
    CHECK(fabsf(weight - 37.5f) < 2, (String("Ablage auf der Waage: ") + String(weight, 1) + " g").c_str());
    shot("10_tara_knopf");
    tap(TB_X + TB_W / 2, TB_Y + TB_H / 2); run(1500);
    CHECK(fabsf(weight) < 1.5f, (String("Tara per Touch -> ") + String(weight, 1) + " g").c_str());
    CHECK(lastFooter == "Tara gesetzt" || localMsg == "Tara gesetzt", "Display meldet 'Tara gesetzt'");
    long off = prefs.getLong("offset", 0);
    tap(200, 200); run(800);
    CHECK(prefs.getLong("offset", 0) == off, "Tipp neben den Knopf löst kein Tara aus");
    sim_grams = 0; run(800);
    tap(TB_X + TB_W / 2, TB_Y + TB_H / 2); run(1500);   // Tara zurück auf leere Waage
    CHECK(fabsf(weight) < 1.5f, "leere Waage wieder auf 0");
    tap(160, 120, 6500); run(7000);
    CHECK(tcal.valid, "6 s gedrückt halten richtet den Touch neu ein");
    web.request(HTTP_POST, "/touchcal"); run(3000);
    CHECK(tcal.valid && web.lastBody.find("Kreuz") != std::string::npos, "Neu einrichten über die Einrichtungsseite");
    // Ohne angeschlossenen Touch: wird erkannt, keine Fehlauslösung
    bool keep = touchOk; simTouch.present = false; touchOk = false; touchBegin();
    CHECK(!touchOk, "fehlender Touch-Controller wird erkannt und ignoriert");
    long off2 = prefs.getLong("offset", 0); run(1000);
    CHECK(prefs.getLong("offset", 0) == off2, "kein Tara durch einen nicht angeschlossenen Touch");
    simTouch.present = true; touchOk = keep;
  }

  printf("== WLAN-Symbol mit Signalstärke\n");
  {
    auto barsAfter = [](int rssi) { WiFi.rssiNow = rssi; run(4000, false); return wifiBars(); };
    CHECK(barsAfter(-50) == 4, "starkes Signal: 4 Balken");
    shot("11_wlan_4");
    CHECK(barsAfter(-70) == 2, "mittleres Signal (-70 dBm): 2 Balken");
    CHECK(barsAfter(-80) == 1, "schwaches Signal: 1 Balken (orange)");
    shot("11_wlan_1");
    WiFi.rssiNow = -66; run(4000, false); int b = wifiBars();
    WiFi.rssiNow = -68; run(1500, false);
    CHECK(wifiBars() == b, "kein Flackern an der Grenze zwischen zwei Stufen");
    CHECK(lastHeader.endsWith("|" + String(wifiBars())), "Symbol wird bei neuer Stärke neu gezeichnet");
    WiFi.rssiNow = -52; run(4000, false);
  }

  printf("== Firmware-Update per WLAN\n");
  {
    auto image = [](const std::string& tag, size_t size, size_t markAt) {
      std::string b(size, '\0'); for (size_t i = 0; i < size; i++) b[i] = (char)(rand() & 0xFF);
      b[0] = (char)0xE9; std::string m = "FILAMENTOR-FW:" + tag; m.push_back('\0'); b.replace(markAt, m.size(), m); return b;
    };
    auto save = [](const char* fn, const std::string& d) { FILE* f = fopen(fn, "wb"); fwrite(d.data(), 1, d.size(), f); fclose(f); };
    std::string app = image("waage:1.3.0", 180000, 1436 - 6);   // Kennung liegt über einer Blockgrenze
    save("/tmp/fil_fw.bin", app);
    CHECK(system("curl -s -o /tmp/fil_up.json -w '%{http_code}' --data-binary @/tmp/fil_fw.bin http://127.0.0.1:8111/api/firmware/upload | grep -q 200") == 0, "Firmware 1.3.0 in der App hochgeladen");
    run(600);
    String fwInfo = api("GET", "/api/firmware");
    CHECK(field(fwInfo, "devices.0.fw") == FW_VERSION, (String("Server kennt die Version der Waage: ") + field(fwInfo, "devices.0.fw")).c_str());
    api("POST", "/api/firmware/install", "{\"device\":\"waage\"}");
    int r0 = ESP.restarts; run(1500);
    CHECK(Update.installs == 1 && Update.data == app, "Waage hat die Firmware geladen und vollständig geschrieben");
    CHECK(ESP.restarts == r0 + 1, "Waage startet nach dem Update neu");
    fwInfo = api("GET", "/api/firmware");
    CHECK(field(fwInfo, "devices.0.ota").indexOf("installiert") >= 0, (String("App zeigt: ") + field(fwInfo, "devices.0.ota")).c_str());
    otaShow(-1, ""); otaShow(42, "75 / 176 KB"); shot("8_update"); otaShow(-1, ""); run(400);   // (Neustart im echten Gerät)

    String err;
    bool okBad = ota::fromUrl(cfg.server + "/api/firmware/waage.bin", cfg.token, "00000000000000000000000000000000", err);
    CHECK(!okBad && err.indexOf("MD5") >= 0, (String("falsche Prüfsumme wird erkannt: ") + err).c_str());
    okBad = ota::fromUrl(cfg.server + "/api/firmware/waage.bin", "falsch", "", err);
    CHECK(!okBad && err.indexOf("401") >= 0, (String("ohne gültigen Token kein Download: ") + err).c_str());
    CHECK(Update.installs == 1, "fehlgeschlagene Updates installieren nichts");

    printf("== Firmware-Update über die Einrichtungsseite\n");
    std::string app2 = image("waage:1.3.1", 90000, 50000);
    int code = web.requestUpload("/update", app2);
    CHECK(code == 200 && Update.installs == 2 && Update.data == app2, "firmware.bin hochgeladen und installiert");
    std::string merged(0x10000, (char)0xFF); merged[0x1000] = (char)0xE9; merged[0x8000] = (char)0xAA; merged[0x8001] = 0x50; merged += app2;
    code = web.requestUpload("/update", merged);
    CHECK(code == 200 && Update.installs == 3 && Update.data == app2, "Komplett-Image aus dem Webinstaller wird erkannt (nur App-Teil geschrieben)");
    code = web.requestUpload("/update", image("komplett:1.3.1", 60000, 3000));
    CHECK(code == 400 && Update.installs == 3 && web.lastBody.find("nicht die passende") != std::string::npos, "Firmware der Komplettversion wird abgelehnt");
    std::string junk(40000, 'x');
    code = web.requestUpload("/update", junk);
    CHECK(code == 400 && web.lastBody.find("keine ESP32-Firmware") != std::string::npos, "falsche Datei wird abgelehnt");
    code = web.requestUpload("/update", app2, true);
    CHECK(code == 400 && Update.installs == 3, "abgebrochener Upload installiert nichts");
    otaShow(-1, ""); run(400);
  }

  printf("== Server weg\n");
  if (system("pkill -f filamentor_test_app")) {}
  run(3000); shot("6_offline");
  CHECK(!online, "Server offline erkannt");
  CHECK(fabsf(weight) < 2, "Waage misst weiter");

  printf("\nErgebnis: %d OK, %d Fehler\n", passes, fails);
  return fails ? 1 : 0;
}
