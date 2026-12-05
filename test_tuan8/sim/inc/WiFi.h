#pragma once
#include "Arduino.h"
#define WL_CONNECTED 3
#define WL_DISCONNECTED 6
#define WIFI_STA 1
extern bool sim_wifi_ok;
void sim_net_drop();
class IPAddress { public: String toString() const { return String("10.13.37.2"); } };
class WiFiClass { public:
  int status() { return sim_wifi_ok ? WL_CONNECTED : WL_DISCONNECTED; }
  void mode(int) {} void setAutoReconnect(bool) {}
  void begin(const char*, const char*, int = 0) {} void disconnect() {}
  int RSSI() { return -52; } IPAddress localIP() { return IPAddress(); } };
extern WiFiClass WiFi;
class Client {};
class WiFiClient : public Client { public: void stop() { sim_net_drop(); } };
