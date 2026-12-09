// Simulation der ESP32-Komplettversion (Webserver + Datenbank im Flash)
#include "main.cpp"
#include <string>
float sim_grams = 0, sim_noise = 0.15f;
SimTag sim_tag;
void sim_on_delay(unsigned long ms) { sim_ms += ms; }
static int fails = 0, passes = 0;
#define CHECK(c, msg) do { if (c) { passes++; printf("  OK    %s\n", msg); } else { fails++; printf("  FEHLER %s\n", msg); } } while (0)
static void run(unsigned long ms) { uint64_t end = sim_ms + ms; while (sim_ms < end) { loop(); sim_ms += 10; } }
static std::string req(HTTPMethod m, const char* uri, const char* body = "") { int c = server.request(m, uri, body); if (c != 200) printf("  (%s -> %d %s)\n", uri, c, server.lastBody.c_str()); return server.lastBody; }
static JsonDocument js(const std::string& s) { JsonDocument d; deserializeJson(d, s.c_str()); return d; }
int main() {
  Serial.quiet = true; setvbuf(stdout, nullptr, _IONBF, 0); srand(3);
  printf("== Start\n"); setup();
  CHECK(nfcOk, "NFC-Leser erkannt"); CHECK(!apMode, "WLAN verbunden");
  CHECK(server.request(HTTP_GET, "/") == 200 && server.lastBody.find("<!DOCTYPE html>") != std::string::npos, "Weboberfläche wird ausgeliefert");
  printf("== Kalibrieren\n");
  sim_grams = 0; req(HTTP_POST, "/api/tare", "{}"); run(1500);
  sim_grams = 500; run(1500); req(HTTP_POST, "/api/calibrate", "{\"grams\":500}"); run(1500);
  CHECK(calibrated && fabsf(weight - 500) < 1.5f, (std::string("500 g -> ") + std::to_string(weight)).c_str());
  sim_grams = 0; run(1500);
  printf("== Spule anlegen, Tag beschreiben\n");
  req(HTTP_POST, "/api/spools", "{\"id\":\"s1\",\"brand\":\"Prusament\",\"material\":\"PETG\",\"colorName\":\"Galaxy Black\",\"hex\":\"#25272b\",\"net\":1000,\"tare\":193,\"remaining\":640}");
  memset(sim_tag.mem, 0, sizeof sim_tag.mem); uint8_t cc[4] = {0xE1, 0x10, 0x3E, 0}; memcpy(sim_tag.mem + 12, cc, 4); sim_tag.mem[16] = 3; sim_tag.mem[18] = 0xFE;
  sim_tag.present = true; run(600);
  req(HTTP_POST, "/api/nfc/write", "{\"id\":\"s1\"}"); run(1500);
  auto d = js(req(HTTP_GET, "/api/spools"));
  CHECK(String(d[0]["nfc"] | "") == "04:AA:BB:CC:DD:EE:01" && sim_tag.writes > 0, "Tag beschrieben und UID gespeichert");
  sim_tag.present = false; run(61000);
  CHECK(curUid.isEmpty(), "Tag verfällt nach 60 s ohne Auflegen");
  printf("== Scannen, wegnehmen, auflegen\n");
  sim_tag.uid[6] = 0x09; sim_tag.present = true; run(700);   // anderer Tag, gleiche NDEF-ID
  CHECK(curSpoolId == "s1", "Spule über NDEF-ID erkannt");
  sim_tag.present = false; run(3000);
  sim_grams = 893.4f; run(4000);
  d = js(req(HTTP_GET, "/api/spools"));
  CHECK((int)(d[0]["remaining"] | 0) == 700, (std::string("automatisch gebucht: ") + std::to_string((int)(d[0]["remaining"] | 0)) + " g (erwartet 700)").c_str());
  CHECK(lastMsg.indexOf("gebucht") >= 0, lastMsg.c_str());
  sim_grams = 0; run(2500);
  CHECK(curUid.isEmpty(), "nach dem Abnehmen vergessen");
  printf("== Export / Import / Löschen\n");
  std::string ex = req(HTTP_GET, "/api/export");
  CHECK(server.headers.count("Content-Disposition") && ex.find("Galaxy Black") != std::string::npos, "Export als Datei");
  req(HTTP_POST, "/api/import", "[{\"id\":\"imp1\",\"brand\":\"eSun\",\"material\":\"TPU\",\"net\":1000,\"remaining\":355,\"log\":[]},{\"brand\":\"ohne ID\",\"remaining\":10}]");
  d = js(req(HTTP_GET, "/api/spools"));
  CHECK(d.as<JsonArray>().size() == 3, (std::string("Import: ") + std::to_string(d.as<JsonArray>().size()) + " Spulen").c_str());
  req(HTTP_POST, "/api/spools/delete", "{\"id\":\"imp1\"}");
  d = js(req(HTTP_GET, "/api/spools"));
  CHECK(d.as<JsonArray>().size() == 2, "Löschen");
  CHECK(fsmock::files().count("/spools.json") == 1, "Datenbank im Flash gespeichert");
  CHECK(server.request(HTTP_POST, "/api/spools", "kein json") == 400, "kaputtes JSON wird abgelehnt");
  printf("== Firmware-Update über die Weboberfläche\n");
  {
    auto image = [](const std::string& tag, size_t size) {
      std::string b(size, 'a'); b[0] = (char)0xE9; std::string m = "FILAMENTOR-FW:" + tag; m.push_back('\0'); b.replace(size / 3, m.size(), m); return b;
    };
    int n0 = (int)spools().size();
    std::string fw = image("komplett:1.3.0", 120000);
    int code = server.requestUpload("/api/update", fw);
    CHECK(code == 200 && Update.installs == 1 && Update.data == fw && ESP.restarts == 1, "Firmware hochgeladen, installiert, Neustart");
    code = server.requestUpload("/api/update", image("waage:1.3.0", 50000));
    CHECK(code == 400 && Update.installs == 1, "Firmware der NAS-Waage wird abgelehnt");
    CHECK((int)spools().size() == n0, "Spulen bleiben beim Update erhalten");
    CHECK(server.request(HTTP_GET, "/api/settings") == 200 && server.lastBody.find("\"version\":\"" FW_VERSION "\"") != std::string::npos, "Version wird angezeigt");
  }

  printf("\nErgebnis: %d OK, %d Fehler\n", passes, fails);
  return fails ? 1 : 0;
}
