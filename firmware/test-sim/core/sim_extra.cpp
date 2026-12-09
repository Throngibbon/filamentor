#include "LittleFS.h"
#include "ESPmDNS.h"
namespace fsmock { std::map<std::string, std::string>& files() { static std::map<std::string, std::string> f; return f; } }
FSMock LittleFS; MDNSResponder MDNS;
