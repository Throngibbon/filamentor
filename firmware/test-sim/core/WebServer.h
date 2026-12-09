#pragma once
#include "Arduino.h"
#include <functional>
#include <map>
#include <string>
#include <vector>
#include <algorithm>
#include <cstring>
enum HTTPUploadStatus { UPLOAD_FILE_START, UPLOAD_FILE_WRITE, UPLOAD_FILE_END, UPLOAD_FILE_ABORTED };
struct HTTPUpload { HTTPUploadStatus status; String filename, name, type; size_t totalSize = 0, currentSize = 0; uint8_t buf[1436]; };
enum HTTPMethod { HTTP_ANY, HTTP_GET, HTTP_HEAD, HTTP_POST, HTTP_PUT, HTTP_PATCH, HTTP_DELETE, HTTP_OPTIONS };
class WebServer {
 public:
  typedef std::function<void(void)> THandlerFunction;
  struct Route { std::string uri; HTTPMethod m; THandlerFunction f; THandlerFunction uf; };
  HTTPUpload up;
  HTTPUpload& upload() { return up; }
  std::vector<Route> routes; THandlerFunction nf;
  std::map<std::string, std::string> args; std::map<std::string, std::string> headers;
  int lastCode = 0; std::string lastType, lastBody;
  WebServer(int port = 80) { (void)port; }
  void on(const String& uri, HTTPMethod m, THandlerFunction f) { routes.push_back({uri.c_str(), m, f, nullptr}); }
  void on(const String& uri, HTTPMethod m, THandlerFunction f, THandlerFunction uf) { routes.push_back({uri.c_str(), m, f, uf}); }
  // Testhilfe: Datei-Upload (multipart) in Blöcken wie beim echten WebServer
  int requestUpload(const std::string& uri, const std::string& file, bool abortMid = false) {
    args.clear(); headers.clear(); lastCode = 0;
    for (auto& r : routes) if (r.uri == uri && r.uf) {
      up.status = UPLOAD_FILE_START; up.totalSize = 0; up.currentSize = 0; r.uf();
      for (size_t o = 0; o < file.size(); o += sizeof up.buf) {
        size_t n = std::min(sizeof up.buf, file.size() - o);
        memcpy(up.buf, file.data() + o, n); up.currentSize = n; up.totalSize += n; up.status = UPLOAD_FILE_WRITE; r.uf();
        if (abortMid && o > file.size() / 2) { up.status = UPLOAD_FILE_ABORTED; r.uf(); r.f(); return lastCode; }
      }
      up.status = UPLOAD_FILE_END; up.currentSize = 0; r.uf();
      r.f(); return lastCode;
    }
    return 404;
  }
  void onNotFound(THandlerFunction f) { nf = f; }
  void begin() {}
  void handleClient() {}
  bool hasArg(const String& n) { return args.count(n.c_str()) > 0; }
  String arg(const String& n) { auto i = args.find(n.c_str()); return i == args.end() ? String("") : String(i->second.c_str()); }
  void sendHeader(const String& k, const String& v, bool = false) { headers[k.c_str()] = v.c_str(); }
  void send(int code, const char* type = "", const String& body = String("")) { lastCode = code; lastType = type; lastBody = body.c_str(); }
  void send(int code, const String& type, const String& body) { send(code, type.c_str(), body); }
  void send_P(int code, PGM_P type, PGM_P body) { send(code, type, String(body)); }
  // Testhilfe: Anfrage ausführen
  int request(HTTPMethod m, const std::string& uri, const std::string& body = "") {
    args.clear(); if (!body.empty()) args["plain"] = body; headers.clear(); lastCode = 0;
    for (auto& r : routes) if (r.uri == uri && (r.m == m || r.m == HTTP_ANY)) { r.f(); return lastCode; }
    if (nf) { nf(); }
    return lastCode;
  }
};
