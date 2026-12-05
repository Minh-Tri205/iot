#pragma once
#include "Arduino.h"
#define DHT22 22
extern float sim_temp, sim_hum; extern bool sim_dht_fail;
class DHT { public: DHT(uint8_t, uint8_t) {} void begin() {}
  float readTemperature() { return sim_dht_fail ? NAN : sim_temp; }
  float readHumidity()    { return sim_dht_fail ? NAN : sim_hum; } };
