// Bộ chạy thử firmware trên PC: giả lập cảm biến, relay, Wi-Fi/MQTT, đồng hồ.
// Chế độ "fast" (mặc định): đồng hồ ảo, đọc kịch bản từ stdin, chạy nhanh hơn thời gian thật.
// Chế độ "--realtime": đồng hồ thật, stdin không chặn, dùng với bridge.py để nối broker MQTT thật.
// Kịch bản (mỗi dòng):
//   @t 35  @h 40  @ao 3500  @do 1|0 (0 = ướt)  @d 40|nan  @dhtfail 1|0
//   @fillrate <cm/s>  @sprayrate <cm/s>   (tùy chọn: mô phỏng nước vào/ra bồn)
//   @mqtt <payload>   (lệnh tới topic .../cmd)
//   @run <giây>       (chỉ chế độ fast)
//   @wifi 0|1         (mất / có Wi-Fi)
//   dòng khác: gõ vào Serial (vd: a1, net0, s)
#include "Arduino.h"
#include "WiFi.h"
#include "PubSubClient.h"
#include <chrono>
#include <iostream>
#include <sstream>
#include <poll.h>
#include <unistd.h>

void setup();
void loop();

// ---------- trạng thái giả lập ----------
float sim_temp = 28, sim_hum = 45; bool sim_dht_fail = false;
int   sim_rain_ao = 3500, sim_rain_do = HIGH;      // HIGH = khô
float sim_dist = 40;                               // cm, NAN = không có tiếng vọng
float sim_fill_rate = 0, sim_spray_rate = 0;       // cm/s
bool  sim_wifi_ok = true;
static bool realtime = false;
static uint64_t vclock_us = 0;
static auto t0 = std::chrono::steady_clock::now();
static int pin_val[64];
SimSerial Serial;
WiFiClass WiFi;
MQTT_CALLBACK_SIGNATURE_T sim_mqtt_cb;
unsigned sim_mqtt_bufsize = 256;
static bool mqtt_conn = false;
static std::string cmd_topic;
static std::string serial_in;

static uint64_t now_us() {
  if (!realtime) return vclock_us;
  return std::chrono::duration_cast<std::chrono::microseconds>(std::chrono::steady_clock::now() - t0).count();
}
unsigned long millis() { return (unsigned long)(now_us() / 1000); }
unsigned long micros() { return (unsigned long)now_us(); }
void delay(unsigned long ms) { if (!realtime) vclock_us += ms * 1000ULL; else usleep(ms * 1000); }
void delayMicroseconds(unsigned int us) { if (!realtime) vclock_us += us; }
void pinMode(uint8_t, uint8_t) {}
void digitalWrite(uint8_t p, uint8_t v) {
  // Tuần 8: báo thời điểm relay bơm (26) / van cấp (13) đổi trạng thái để đo độ trễ lệnh -> relay
  if ((p == 26 || p == 13) && pin_val[p] != v) { std::printf("@@PIN %d %d %.3f\n", p, v, now_us() / 1e6); std::fflush(stdout); }
  pin_val[p] = v;
}
int  digitalRead(uint8_t p) { return p == 27 ? sim_rain_do : pin_val[p]; }
int  analogRead(uint8_t p) { return p == 34 ? sim_rain_ao : 0; }
unsigned long pulseIn(uint8_t, uint8_t, unsigned long) {
  if (std::isnan(sim_dist)) return 0;
  return (unsigned long)(sim_dist * 2.0f / 0.0343f);
}
long random(long b) { return rand() % b; }
long random(long a, long b) { return a + rand() % (b - a); }
void randomSeed(unsigned long s) { srand(s); }

static void out_line(const std::string& s) {
  std::printf("[t=%7.1f] %s\n", now_us() / 1e6, s.c_str());
  std::fflush(stdout);
}
static std::string serial_out;
size_t SimSerial::print(const char* s) {
  for (const char* p = s; *p; p++) {
    if (*p == '\n') { out_line(serial_out); serial_out.clear(); }
    else serial_out += *p;
  }
  return strlen(s);
}
size_t SimSerial::printf(const char* fmt, ...) {
  char buf[2048]; va_list ap; va_start(ap, fmt); int n = vsnprintf(buf, sizeof buf, fmt, ap); va_end(ap);
  print(buf); return n;
}
int SimSerial::available() { return (int)serial_in.size(); }
int SimSerial::read() { if (serial_in.empty()) return -1; char c = serial_in[0]; serial_in.erase(0, 1); return c; }

// ---------- MQTT giả lập ----------
bool sim_mqtt_connect(const char* id, const char* wt, bool wr, const char* wm) {
  if (!sim_wifi_ok) return false;
  mqtt_conn = true;
  std::printf("@@CONNECT %s\t%s\t%d\t%s\n", id, wt, wr ? 1 : 0, wm); std::fflush(stdout);
  return true;
}
bool sim_mqtt_connected() { return mqtt_conn && sim_wifi_ok; }
bool sim_mqtt_publish(const char* t, const char* p, bool r) {
  if (!sim_mqtt_connected()) return false;
  if (strlen(p) + strlen(t) + 8 > sim_mqtt_bufsize) { out_line("[SIM] PUB quá buffer"); return false; }
  std::printf("@@PUB %.1f\t%d\t%s\t%s\n", now_us() / 1e6, r ? 1 : 0, t, p); std::fflush(stdout);
  return true;
}
void sim_mqtt_subscribe(const char* t, int) {
  cmd_topic = t; std::printf("@@SUB %s\n", t); std::fflush(stdout);
}
void sim_net_drop() {
  if (mqtt_conn) { mqtt_conn = false; std::printf("@@DROP\n"); std::fflush(stdout); }
}
static void deliver(const std::string& payload) {
  if (!sim_mqtt_connected() || !sim_mqtt_cb) { out_line("[SIM] Bỏ lệnh MQTT: thiết bị chưa kết nối"); return; }
  std::string t = cmd_topic; std::string p = payload;
  sim_mqtt_cb((char*)t.c_str(), (uint8_t*)p.data(), p.size());
}

// ---------- vật lý bồn (tùy chọn) ----------
static uint64_t last_phys = 0;
static void physics() {
  uint64_t n = now_us(); double dt = (n - last_phys) / 1e6; last_phys = n;
  if (std::isnan(sim_dist)) return;
  if (pin_val[13] == HIGH) sim_dist -= sim_fill_rate * dt;
  if (pin_val[26] == HIGH) sim_dist += sim_spray_rate * dt;
  if (sim_dist < 20) sim_dist = 20; if (sim_dist > 100) sim_dist = 100;
}

static void step() { physics(); loop(); }

static bool directive(const std::string& line) {
  if (line.empty()) return true;
  if (line[0] != '@') { serial_in += line + "\n"; return true; }
  std::istringstream is(line); std::string k; is >> k;
  std::string rest; std::getline(is, rest); if (!rest.empty() && rest[0] == ' ') rest.erase(0, 1);
  auto f = [&]() { return rest == "nan" ? NAN : std::stof(rest); };
  if (k == "@t") sim_temp = f();
  else if (k == "@h") sim_hum = f();
  else if (k == "@ao") sim_rain_ao = std::stoi(rest);
  else if (k == "@do") sim_rain_do = std::stoi(rest) ? HIGH : LOW;
  else if (k == "@d") sim_dist = f();
  else if (k == "@dhtfail") sim_dht_fail = std::stoi(rest) != 0;
  else if (k == "@fillrate") sim_fill_rate = f();
  else if (k == "@sprayrate") sim_spray_rate = f();
  else if (k == "@wifi") { sim_wifi_ok = std::stoi(rest) != 0; if (!sim_wifi_ok) sim_net_drop(); }
  else if (k == "@mqtt") deliver(rest);
  else if (k == "@mqttlost") mqtt_conn = false;   // Tuần 8: bridge báo mất kết nối broker (broker sập / mạng)
  else if (k == "@note") out_line("##### " + rest);
  else if (k == "@quit") return false;
  else if (k == "@run") {
    if (realtime) return true;
    uint64_t end = vclock_us + (uint64_t)(std::stod(rest) * 1e6);
    while (vclock_us < end) { step(); vclock_us += 20000; }
  }
  else out_line("[SIM] Không hiểu: " + line);
  return true;
}

int main(int argc, char** argv) {
  realtime = (argc > 1 && std::string(argv[1]) == "--realtime");
  setup();
  if (!realtime) {
    std::string line;
    while (std::getline(std::cin, line)) if (!directive(line)) break;
    return 0;
  }
  std::string buf;
  for (;;) {
    pollfd pf{0, POLLIN, 0};
    while (poll(&pf, 1, 0) > 0 && (pf.revents & POLLIN)) {
      char c[512]; ssize_t n = ::read(0, c, sizeof c);
      if (n <= 0) return 0;
      buf.append(c, n);
      size_t pos;
      while ((pos = buf.find('\n')) != std::string::npos) {
        std::string l = buf.substr(0, pos); buf.erase(0, pos + 1);
        if (!directive(l)) return 0;
      }
    }
    step();
    usleep(5000);
  }
}

// newlib của ESP32 có sẵn itoa/utoa; glibc thì không -> tự viết
extern "C" char* utoa(unsigned value, char* s, int base) {
  char tmp[40]; int i = 0;
  do { int d = value % base; tmp[i++] = d < 10 ? '0' + d : 'a' + d - 10; value /= base; } while (value);
  int j = 0; while (i) s[j++] = tmp[--i]; s[j] = 0; return s;
}
extern "C" char* itoa(int value, char* s, int base) {
  if (value < 0 && base == 10) { s[0] = '-'; utoa((unsigned)(-(long)value), s + 1, base); return s; }
  return utoa((unsigned)value, s, base);
}
