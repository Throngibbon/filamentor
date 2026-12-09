// Echter HTTP-Client (POST/GET über TCP) – spricht mit dem lokal laufenden Filamentor-Server
#pragma once
#include "Arduino.h"
#include <string>
#include <vector>
#include <sys/socket.h>
#include <netdb.h>
#include <unistd.h>
#include <sys/time.h>
// Antwort-Stream für getStreamPtr()
class WiFiClient : public Stream {
 public:
  std::string buf; size_t pos = 0; size_t chunk = 700;   // liefert die Daten in Häppchen wie über TCP
  int available() override { size_t r = buf.size() - pos; return (int)(r < chunk ? r : chunk); }
  int read() override { return pos < buf.size() ? (uint8_t)buf[pos++] : -1; }
  int peek() override { return pos < buf.size() ? (uint8_t)buf[pos] : -1; }
  size_t write(uint8_t) override { return 0; }
  using Print::write;
  bool connected() { return pos < buf.size(); }
};
class HTTPClient {
  std::string host, path, resp; int port = 80; std::vector<std::pair<std::string, std::string>> hdr; unsigned long to = 5000;
 public:
  void setTimeout(unsigned long t) { to = t; }
  bool begin(const String& url) {
    std::string u = url.c_str(); hdr.clear(); resp.clear();
    if (u.rfind("http://", 0) != 0) { return false; }
    u = u.substr(7);
    auto sl = u.find('/'); std::string hp = u.substr(0, sl); path = sl == std::string::npos ? "/" : u.substr(sl);
    auto c = hp.find(':'); host = hp.substr(0, c); port = c == std::string::npos ? 80 : atoi(hp.substr(c + 1).c_str()); return true;
  }
  void addHeader(const String& k, const String& v) { hdr.push_back({k.c_str(), v.c_str()}); }
  int sendRequest(const char* method, const String& body) {
    addrinfo h{}, *r; h.ai_socktype = SOCK_STREAM;
    if (getaddrinfo(host.c_str(), std::to_string(port).c_str(), &h, &r)) return -1;
    int fd = socket(r->ai_family, SOCK_STREAM, 0);
    timeval tv{(long)(to / 1000), (long)((to % 1000) * 1000)}; setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &tv, sizeof tv);
    if (connect(fd, r->ai_addr, r->ai_addrlen)) { freeaddrinfo(r); close(fd); return -1; }
    freeaddrinfo(r);
    std::string q = std::string(method) + " " + path + " HTTP/1.1\r\nHost: " + host + "\r\nConnection: close\r\nContent-Length: " + std::to_string(body.length()) + "\r\n";
    for (auto& kv : hdr) q += kv.first + ": " + kv.second + "\r\n";
    q += "\r\n"; q += body.c_str();
    send(fd, q.data(), q.size(), 0);
    std::string all; char b[4096]; ssize_t n;
    while ((n = recv(fd, b, sizeof b, 0)) > 0) all.append(b, n);
    close(fd);
    if (all.size() < 12) return -11;
    int code = atoi(all.substr(9, 3).c_str());
    auto p = all.find("\r\n\r\n"); resp = p == std::string::npos ? "" : all.substr(p + 4);
    return code;
  }
  int POST(const String& body) { return sendRequest("POST", body); }
  int GET() { return sendRequest("GET", String("")); }
  String getString() { return String(resp.c_str()); }
  int getSize() { return (int)resp.size(); }
  WiFiClient stream;
  WiFiClient* getStreamPtr() { stream.buf = resp; stream.pos = 0; return &stream; }
  void end() {}
};
