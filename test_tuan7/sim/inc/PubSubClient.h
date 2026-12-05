#pragma once
#include "Arduino.h"
#include "WiFi.h"
typedef std::function<void(char*, uint8_t*, unsigned int)> MQTT_CALLBACK_SIGNATURE_T;
bool sim_mqtt_connect(const char* id, const char* willTopic, bool willRetain, const char* willMsg);
bool sim_mqtt_connected();
bool sim_mqtt_publish(const char* topic, const char* payload, bool retained);
void sim_mqtt_subscribe(const char* topic, int qos);
extern MQTT_CALLBACK_SIGNATURE_T sim_mqtt_cb;
extern unsigned sim_mqtt_bufsize;
class PubSubClient { public:
  PubSubClient(Client&) {}
  PubSubClient& setServer(const char*, uint16_t) { return *this; }
  PubSubClient& setCallback(MQTT_CALLBACK_SIGNATURE_T cb) { sim_mqtt_cb = cb; return *this; }
  PubSubClient& setKeepAlive(uint16_t) { return *this; }
  bool setBufferSize(uint16_t n) { sim_mqtt_bufsize = n; return true; }
  bool connect(const char* id, const char* u, const char* p, const char* wt, uint8_t wq, bool wr, const char* wm) {
    (void)u; (void)p; (void)wq; return sim_mqtt_connect(id, wt, wr, wm); }
  bool connected() { return sim_mqtt_connected(); }
  bool publish(const char* t, const char* pl, bool r) { return sim_mqtt_publish(t, pl, r); }
  bool subscribe(const char* t, uint8_t q) { sim_mqtt_subscribe(t, q); return true; }
  bool loop() { return true; }
  int state() { return sim_mqtt_connected() ? 0 : -2; } };
