/*
 * Đề tài 26 – Dàn phun sương làm mát sân vườn – Firmware V5.2 (Tuần 9: kiểm thử hệ thống)
 *
 * MỚI Ở V5.2: bản tin state (retained, gửi lại mỗi 30 s) kèm "alerts": danh sách mã cảnh báo đang hiệu lực.
 *   Event ALERT/ALERT_CLEAR chỉ gửi lúc đổi trạng thái nên mất nếu lúc đó mất mạng, hoặc Node-RED
 *   khởi động lại thì quên. Node-RED đối chiếu danh sách này để bổ sung / xóa cảnh báo bị lỡ.
 *
 * Firmware V5.1 (Tuần 8: tích hợp đầu-cuối)
 *
 * MỚI Ở V5.1 (chỉ phần truyền thông, luật giữ nguyên V5):
 *   - "seq": mọi bản tin JSON gửi lên có số thứ tự tăng dần -> Node-RED đếm bản tin mất,
 *     phát hiện thiết bị khởi động lại (seq/up quay về nhỏ)
 *   - Chống thực hiện lệnh lặp: broker QoS 1 có thể giao một lệnh 2 lần; nhớ 8 id gần nhất,
 *     lệnh trùng id chỉ trả lại kết quả cũ, không chạy lại
 *   - Lệnh {"cmd":"ping"}: trả "pong" ngay, không đổi trạng thái -> Node-RED đo độ trễ khứ hồi
 *
 * Firmware V5 (Tuần 7)
 * Tuần 7 – Business rules & abnormal scenarios (xây trên V4.1: Wi-Fi + MQTT, không van phun)
 *
 * MỚI Ở V5 (so với V4.1):
 *   R9  – Mức phun theo nhiệt độ: nóng hơn thì phun lâu hơn, nghỉ ngắn hơn (3 mức)
 *   R10 – Tiết kiệm nước: bồn < 30 % thì chỉ cho phun mức 1
 *   R11 – Lệnh tay có thời hạn: bơm bật tay tự tắt sau MANUAL_SPRAY_MAX,
 *         MANUAL tự về AUTO sau MANUAL_TIMEOUT không có lệnh tay mới
 *         (lệnh MQTT có "hold":true thì giữ MANUAL, dùng cho luật lịch R5 / hạn mức R6)
 *   E1  – Mất nước cấp: van cấp mở mà bồn không lên >= 2 % sau FILL_CHECK -> đóng van,
 *         chờ FILL_RETRY rồi thử lại; hỏng 3 lần liền -> khóa châm bồn (FILL_LOCK),
 *         mở khóa bằng lệnh tay "mở van cấp" sau khi đã kiểm tra
 *   E3  – Cảm biến mưa mâu thuẫn: DO và AO báo trái nhau kéo dài -> cảnh báo RAIN_SENSOR,
 *         vẫn coi như có mưa (thiên về an toàn: không phun)
 *   (E2 – van cấp kẹt mở – phát hiện ở Node-RED vì cần so sánh xu hướng theo thời gian)
 *
 * Phần dưới giữ nguyên mô tả của V4.1:
 * Tầng 2 – Network / Connectivity: ESP32 + Wi-Fi + MQTT
 *
 * Đường nước:
 *   Nước máy -> [Van cấp] -> BỒN -> [Bơm] -> Lọc + van một chiều -> Ống -> Béc phun sương
 *   (Bản này bỏ van phun: bật/tắt bơm là bật/tắt phun; béc dùng loại có van chống nhỏ giọt)
 *
 * Mới so với V3:
 *   - Kết nối Wi-Fi (Wokwi-GUEST) và MQTT broker công cộng
 *   - Uplink  : gửi telemetry (5 s), state (khi đổi + 30 s), event, ack, config
 *   - Downlink: nhận lệnh JSON trên topic .../cmd, trả kết quả trên .../cmd/ack
 *   - Tự kết nối lại Wi-Fi/MQTT, thời gian chờ tăng dần 2 s -> 30 s
 *   - Last Will: broker tự báo "offline" khi thiết bị mất kết nối đột ngột
 *   - Mất mạng thì các luật tự động vẫn chạy bình thường tại thiết bị
 *
 * TOPIC (BASE = phunsuong07/<GROUP_ID>/<DEVICE_ID>):
 *   BASE/status     PUB  retained  "online" / "offline" (Last Will)
 *   BASE/telemetry  PUB            số đo cảm biến, mỗi 5 s
 *   BASE/state      PUB  retained  chế độ, trạng thái, bơm/van cấp, khi thay đổi + mỗi 30 s
 *   BASE/event      PUB            đổi trạng thái, cảnh báo, van cấp đóng/mở, mạng
 *   BASE/config     PUB  retained  bảng thông số, khi kết nối hoặc khi được hỏi
 *   BASE/cmd        SUB  QoS 1     lệnh điều khiển
 *   BASE/cmd/ack    PUB            kết quả thực hiện lệnh
 *
 * LUẬT (giữ nguyên V3):
 *   R1 – Làm mát : T >= 32 & H < 60 & bồn >= 20% & không mưa -> phun
 *                  dừng khi T <= 30 hoặc H >= 70; mỗi đợt phun / nghỉ theo mức R9
 *   R2 – Mưa     : có mưa -> dừng; tạnh vẫn khóa thêm RAIN_LOCKOUT
 *   R3 – Châm bồn: < 30% mở van cấp, >= 90% đóng (V5: chạy cả khi MANUAL "giữ" của R5/R6)
 *   R4 – An toàn : bồn < 10% khóa bơm, >= 95% đóng van cấp, cảm biến lỗi -> dừng hết
 *
 * Lệnh Serial:
 *   p1/p0 bơm | f1/f0 van cấp | on/off phun (= bật/tắt bơm)
 *   a1/a0 auto/manual | s trạng thái | c thông số | h trợ giúp | fr mở khóa châm bồn (E1)
 *   net0/net1 giả lập mất mạng / có mạng lại | log0/log1 tắt/bật log PUB
 */

#include <Arduino.h>
#include <WiFi.h>
#include <PubSubClient.h>
#include <ArduinoJson.h>
#include <DHT.h>

// ===================== CẤU HÌNH MẠNG =====================
const char* WIFI_SSID    = "Wokwi-GUEST";
const char* WIFI_PASS    = "";
const int   WIFI_CHANNEL = 6;            // Wokwi-GUEST ở kênh 6 -> kết nối nhanh hơn

// 1 = HiveMQ chạy trên Docker ở máy bạn (chỉ dùng được khi chạy Wokwi trong VS Code)
// 0 = broker công cộng broker.hivemq.com (dùng được cả Wokwi web lẫn VS Code)
#define USE_LOCAL_BROKER 1
#if USE_LOCAL_BROKER
const char*    MQTT_HOST = "host.wokwi.internal";   // tên đặc biệt Wokwi dùng để trỏ về máy tính của bạn
#else
const char*    MQTT_HOST = "broker.hivemq.com";
#endif
const uint16_t MQTT_PORT = 1883;

// BẮT BUỘC ĐỔI GROUP_ID cho riêng nhóm (vd: MSSV) – broker công cộng, ai cũng thấy topic
const char* GROUP_ID  = "nhom07";
const char* DEVICE_ID = "garden01";

const uint16_t      MQTT_KEEPALIVE_S   = 15;     // broker báo offline sau ~1.5 lần keepalive
const unsigned long WIFI_RETRY_MS      = 10000;
const unsigned long MQTT_RETRY_MIN_MS  = 2000;
const unsigned long MQTT_RETRY_MAX_MS  = 30000;
const unsigned long TELEMETRY_MS       = 5000;
const unsigned long STATE_HEARTBEAT_MS = 30000;

// ===================== CẤU HÌNH CHÂN =====================
#define PIN_DHT          4
#define PIN_RAIN_AO     34   // ADC1 (dùng được khi bật Wi-Fi), input-only
#define PIN_RAIN_DO     27   // LOW = có mưa
#define PIN_US_TRIG     33
#define PIN_US_ECHO     35   // input-only
#define PIN_RELAY_PUMP  26
#define PIN_RELAY_FILL  13

#define DHT_TYPE DHT22

// Relay Wokwi kích mức HIGH. Relay thật thường kích mức LOW -> đổi thành LOW.
const uint8_t RELAY_ON  = HIGH;
const uint8_t RELAY_OFF = (RELAY_ON == HIGH) ? LOW : HIGH;

// ===================== CALIBRATION =====================
// 1 = thời gian rút ngắn để demo trên Wokwi, 0 = thời gian thực tế
#define DEMO_TIMING 1

const float TEMP_ON  = 32.0;
const float TEMP_OFF = 30.0;
const float HUM_ON   = 60.0;
const float HUM_OFF  = 70.0;

const int RAIN_AO_WET        = 1500;
const int RAIN_CONFIRM_COUNT = 2;

const float TANK_EMPTY_DIST_CM = 100.0;
const float TANK_FULL_DIST_CM  = 20.0;
const float US_MIN_CM          = 2.0;
const float US_MAX_VALID_CM    = TANK_EMPTY_DIST_CM + 10.0;

// ===== Giả lập nước vào/ra bồn (chỉ dùng khi chạy Wokwi) =====
// Trên Wokwi, HC-SR04 chỉ là thanh trượt nên mực nước không tự đổi khi van mở hay bơm chạy.
// SIM_TANK = 1: firmware tự tính mực nước: van V2 mở -> tăng dần, bơm chạy -> giảm dần.
// Kéo thanh trượt HC-SR04 (đổi > 1,5 cm) thì mực nước được đặt lại theo thanh trượt.
// Mạch thật: đặt SIM_TANK = 0 để đọc HC-SR04 như bình thường.
#ifndef SIM_TANK
#define SIM_TANK 1
#endif
const float SIM_FILL_PCT_PER_S  = 1.5f;   // van cấp mở: +1,5 %/s (30 % -> 90 % trong 40 s)
const float SIM_SPRAY_PCT_PER_S = 0.5f;   // bơm chạy:   -0,5 %/s (phun 40 s mất 20 %)
const float SIM_RESYNC_CM       = 1.5f;   // thanh trượt đổi hơn mức này -> lấy lại theo cảm biến

const float LEVEL_FILL_ON  = 30.0;
const float LEVEL_FILL_OFF = 90.0;

const float LEVEL_DRY       = 10.0;
const float LEVEL_SPRAY_MIN = 20.0;
const float LEVEL_OVERFLOW  = 95.0;

const int DHT_AVG_N       = 3;
const int RAIN_SAMPLES    = 10;
const int US_SAMPLES      = 5;
const int SENSOR_FAIL_MAX = 3;

const unsigned long SENSOR_INTERVAL_MS  = 2000;

// R9 – Mức phun theo nhiệt độ: chốt mức lúc bắt đầu mỗi đợt phun
struct SprayLevel { float tempMin; unsigned long sprayMs; unsigned long pauseMs; };
const int SPRAY_LEVEL_N = 3;
// R10 – bồn dưới mức này thì chỉ cho phun mức 1 (trùng ngưỡng mở van cấp R3)
const float LEVEL_SAVE = 30.0;

// E1 – Mất nước cấp
const float FILL_MIN_RISE  = 2.0;   // mỗi FILL_CHECK phải tăng ít nhất 2 % (= 1,6 cm, ≈ 16–23 L tùy độ cao nước)
const int   FILL_MAX_TRIES = 3;     // hỏng 3 lần liền -> khóa châm bồn

// E3 – Cảm biến mưa mâu thuẫn
const int RAIN_AO_DRY    = 2500;    // AO > 2500: chắc chắn khô
const int RAIN_AO_SOAKED = 1000;    // AO < 1000: chắc chắn ướt

#if DEMO_TIMING
const SprayLevel SPRAY_LEVELS[SPRAY_LEVEL_N] = {
  { 32.0, 15UL * 1000, 20UL * 1000 },   // mức 1: 32–35 °C
  { 35.0, 30UL * 1000, 15UL * 1000 },   // mức 2: 35–38 °C (= chu kỳ cũ V4.1)
  { 38.0, 40UL * 1000, 10UL * 1000 },   // mức 3: >= 38 °C
};
const unsigned long RAIN_LOCKOUT_MS    = 30UL * 1000;
const unsigned long MANUAL_SPRAY_MAX_MS = 60UL * 1000;     // R11
const unsigned long MANUAL_TIMEOUT_MS   = 120UL * 1000;    // R11
const unsigned long FILL_CHECK_MS       = 45UL * 1000;     // E1
const unsigned long FILL_RETRY_MS       = 60UL * 1000;     // E1
const unsigned long RAIN_MISMATCH_MS    = 30UL * 1000;     // E3
#else
const SprayLevel SPRAY_LEVELS[SPRAY_LEVEL_N] = {
  { 32.0, 3UL * 60 * 1000, 4UL * 60 * 1000 },
  { 35.0, 5UL * 60 * 1000, 2UL * 60 * 1000 },
  { 38.0, 6UL * 60 * 1000, 1UL * 60 * 1000 },
};
const unsigned long RAIN_LOCKOUT_MS    = 30UL * 60 * 1000;
const unsigned long MANUAL_SPRAY_MAX_MS = 15UL * 60 * 1000;
const unsigned long MANUAL_TIMEOUT_MS   = 30UL * 60 * 1000;
const unsigned long FILL_CHECK_MS       = 10UL * 60 * 1000;   // nước máy ~10 L/ph -> 10 ph ≈ 100 L ≈ +8,8 % (từ 30 %)
const unsigned long FILL_RETRY_MS       = 30UL * 60 * 1000;
const unsigned long RAIN_MISMATCH_MS    = 10UL * 60 * 1000;
#endif

// ===================== KIỂU DỮ LIỆU =====================
enum SysState { ST_IDLE, ST_SPRAYING, ST_PAUSE, ST_RAIN_LOCK, ST_FAULT };
const char* STATE_NAME[] = { "IDLE", "SPRAYING", "PAUSE", "RAIN_LOCK", "FAULT" };

struct SensorData {
  float temp = NAN, hum = NAN;
  bool  dhtHasValue = false;
  bool  dhtFault    = false;
  int   dhtFailCount = 0;
  int   rainAo = 0;
  bool  rainDoWet = false;
  bool  raining = false;
  int   rainWetCount = 0, rainDryCount = 0;
  float distCm = NAN;
  float level = NAN;
  bool  levelHasValue = false;
  bool  levelFault = false;
  int   levelFailCount = 0;
};

struct CmdResult { bool ok; String msg; };

// ===================== BIẾN TOÀN CỤC =====================
DHT dht(PIN_DHT, DHT_TYPE);
SensorData data;

float tBuf[DHT_AVG_N], hBuf[DHT_AVG_N];
int   dhtBufCount = 0, dhtBufIdx = 0;

bool pumpOn = false, fillOn = false;
bool autoMode = true;

SysState state = ST_IDLE;
unsigned long stateSinceMs = 0;
unsigned long lastRainMs = 0;

unsigned long lastSensorRead = 0;
String cmdBuffer;

// Tuần 8 – tích hợp đầu-cuối
uint32_t pubSeq = 0;                 // số thứ tự bản tin gửi lên (chỉ tăng khi đang kết nối MQTT)
const int CMD_MEMO_N = 8;            // nhớ kết quả 8 lệnh gần nhất để chống thực hiện lặp
struct CmdMemo { String id; bool ok; String msg; };
CmdMemo cmdMemo[CMD_MEMO_N];
int cmdMemoNext = 0;

// R9 / R10 – mức phun của đợt hiện tại
int curSprayLevel = 0;                                    // 0 = chưa phun, 1..3
bool curSprayLimited = false;                             // true = R10 hạ mức do bồn thấp
unsigned long curSprayMs = SPRAY_LEVELS[1].sprayMs;
unsigned long curPauseMs = SPRAY_LEVELS[1].pauseMs;

// R11 – thời hạn lệnh tay
unsigned long manualSinceMs = 0;     // lúc nhận lệnh tay gần nhất
unsigned long pumpOnSinceMs = 0;     // lúc bơm bật
bool manualHold = false;             // true = giữ MANUAL, không tự về AUTO
bool cmdHold    = false;             // lệnh MQTT đang xử lý có "hold":true

// E1 – giám sát châm bồn
unsigned long fillCheckMs = 0;       // mốc bắt đầu cửa sổ kiểm tra
float fillCheckLevel = NAN;          // mức nước ở mốc đó
unsigned long fillFailMs = 0;        // lúc đóng van do không lên nước
int  fillFailCount = 0;              // số lần hỏng liên tiếp
bool fillWaitRetry = false;          // đang chờ thử lại
bool fillLocked = false;             // hỏng đủ FILL_MAX_TRIES lần -> khóa châm bồn

// E3 – cảm biến mưa mâu thuẫn
unsigned long rainMismatchSince = 0; // lúc bắt đầu lệch
bool rainMismatchOn = false;         // đang lệch
bool rainSensorBad = false;          // mâu thuẫn đủ lâu -> cảnh báo

// Mạng
WiFiClient   wifiClient;
PubSubClient mqtt(wifiClient);
String clientId;
String T_STATUS, T_TELEMETRY, T_STATE, T_EVENT, T_CONFIG, T_CMD, T_ACK;

bool wifiWasConnected = false;
bool mqttWasConnected = false;
bool everConnected    = false;
bool netSimDown       = false;   // lệnh net0: giả lập mất mạng
bool mqttLog          = true;    // in các bản tin PUB ra Serial
unsigned long lastWifiTry = 0, lastMqttTry = 0;
unsigned long mqttRetryMs = MQTT_RETRY_MIN_MS;
unsigned long lastTelemetry = 0, lastStatePub = 0;
unsigned long reconnectCount = 0;
bool stateDirty = true;          // cần gửi lại state

// Khai báo trước
void publishEvent(const char* type, const char* code, const char* level, const String& msg);

void addActiveAlerts(JsonArray arr);   // V5.2 – định nghĩa sau bảng cảnh báo

// ===================== MQTT – GỬI =====================
bool publishRaw(const String& topic, const char* payload, bool retained) {
  if (!mqtt.connected()) return false;
  bool ok = mqtt.publish(topic.c_str(), payload, retained);
  if (mqttLog) Serial.printf("[PUB]%s %s %s\n", ok ? "" : "[LỖI]", topic.c_str(), payload);
  return ok;
}

bool publishJson(const String& topic, JsonDocument& doc, bool retained) {
  if (!mqtt.connected()) return false;          // không tiêu seq khi đang mất kết nối
  doc["seq"] = ++pubSeq;                        // Tuần 8: Node-RED dò bản tin mất theo seq
  char buf[768];                       // = mqtt.setBufferSize
  size_t n = serializeJson(doc, buf, sizeof(buf));
  if (n == 0 || n >= sizeof(buf) - 1) { Serial.println("[MQTT] Bản tin quá dài, bỏ qua"); return false; }
  return publishRaw(topic, buf, retained);
}

double round1(float x) { return roundf(x * 10.0f) / 10.0; }

void publishTelemetry() {
  JsonDocument doc;
  if (data.dhtHasValue && !data.dhtFault) { doc["temp"] = round1(data.temp); doc["hum"] = round1(data.hum); }
  else                                    { doc["temp"] = nullptr;           doc["hum"] = nullptr; }
  doc["rainAo"]  = data.rainAo;
  doc["raining"] = data.raining;
  if (data.levelHasValue && !data.levelFault) { doc["level"] = round1(data.level); doc["dist"] = round1(data.distCm); }
  else                                        { doc["level"] = nullptr;            doc["dist"] = nullptr; }
  doc["dhtOk"]   = !data.dhtFault;
  doc["levelOk"] = !data.levelFault;
  doc["up"]      = millis() / 1000;
  publishJson(T_TELEMETRY, doc, false);
}

// R11: còn bao nhiêu giây thì MANUAL tự về AUTO (-1 = AUTO hoặc đang giữ MANUAL)
long manualLeftS() {
  if (autoMode || manualHold) return -1;
  unsigned long passed = millis() - manualSinceMs;
  return passed < MANUAL_TIMEOUT_MS ? (long)((MANUAL_TIMEOUT_MS - passed) / 1000) : 0;
}

// E1: còn bao nhiêu giây thì thử mở van cấp lại
unsigned long fillRetryLeftS() {
  if (!fillWaitRetry) return 0;
  unsigned long passed = millis() - fillFailMs;
  return passed < FILL_RETRY_MS ? (FILL_RETRY_MS - passed) / 1000 : 0;
}

unsigned long rainLockLeftS() {
  if (data.raining || lastRainMs == 0) return 0;
  unsigned long passed = millis() - lastRainMs;
  return passed < RAIN_LOCKOUT_MS ? (RAIN_LOCKOUT_MS - passed) / 1000 : 0;
}

void publishState() {
  JsonDocument doc;
  doc["mode"]       = autoMode ? "AUTO" : "MANUAL";
  doc["state"]      = STATE_NAME[state];
  doc["pump"]       = pumpOn;
  doc["fill"]       = fillOn;
  doc["stateSec"]   = (millis() - stateSinceMs) / 1000;
  doc["rainLockS"]  = rainLockLeftS();
  doc["sprayLv"]    = curSprayLevel;                        // R9: mức của đợt gần nhất
  doc["sprayLim"]   = curSprayLimited;                      // R10: bị hạ mức do bồn thấp
  doc["sprayS"]     = curSprayMs / 1000;
  doc["pauseS"]     = curPauseMs / 1000;
  doc["manualLeftS"] = manualLeftS();                       // R11: -1 = không áp dụng / giữ MANUAL
  doc["hold"]       = manualHold;
  doc["fillFails"]  = fillFailCount;                        // E1
  doc["fillLock"]   = fillLocked;
  doc["fillRetryS"] = fillRetryLeftS();
  doc["rainSensorOk"] = !rainSensorBad;                     // E3
  addActiveAlerts(doc["alerts"].to<JsonArray>());           // V5.2: cảnh báo đang hiệu lực (Node-RED đối chiếu)
  doc["rssi"]       = WiFi.RSSI();
  doc["reconnects"] = reconnectCount;
  doc["up"]         = millis() / 1000;
  if (publishJson(T_STATE, doc, true)) {
    stateDirty = false;
    lastStatePub = millis();
  }
}

void publishConfig() {
  JsonDocument doc;
  doc["tempOn"]        = TEMP_ON;
  doc["tempOff"]       = TEMP_OFF;
  doc["humOn"]         = HUM_ON;
  doc["humOff"]        = HUM_OFF;
  doc["rainAoWet"]     = RAIN_AO_WET;
  doc["rainLockS"]     = RAIN_LOCKOUT_MS / 1000;
  JsonArray lv = doc["levels"].to<JsonArray>();             // R9: [nhiệt từ, phun s, nghỉ s]
  for (int i = 0; i < SPRAY_LEVEL_N; i++) {
    JsonArray r = lv.add<JsonArray>();
    r.add(SPRAY_LEVELS[i].tempMin);
    r.add(SPRAY_LEVELS[i].sprayMs / 1000);
    r.add(SPRAY_LEVELS[i].pauseMs / 1000);
  }
  doc["levelSave"]     = LEVEL_SAVE;                        // R10
  doc["manSprayMaxS"]  = MANUAL_SPRAY_MAX_MS / 1000;        // R11
  doc["manTimeoutS"]   = MANUAL_TIMEOUT_MS / 1000;
  doc["fillCheckS"]    = FILL_CHECK_MS / 1000;              // E1
  doc["fillMinRise"]   = FILL_MIN_RISE;
  doc["fillRetryS"]    = FILL_RETRY_MS / 1000;
  doc["fillMaxTries"]  = FILL_MAX_TRIES;
  doc["rainMismatchS"] = RAIN_MISMATCH_MS / 1000;           // E3
  doc["fillOn"]        = LEVEL_FILL_ON;
  doc["fillOff"]       = LEVEL_FILL_OFF;
  doc["levelDry"]      = LEVEL_DRY;
  doc["levelSprayMin"] = LEVEL_SPRAY_MIN;
  doc["levelOverflow"] = LEVEL_OVERFLOW;
  doc["demoTiming"]    = (bool)DEMO_TIMING;
  publishJson(T_CONFIG, doc, true);
}

void publishEvent(const char* type, const char* code, const char* level, const String& msg) {
  JsonDocument doc;
  doc["type"]  = type;
  doc["code"]  = code;
  doc["level"] = level;
  doc["msg"]   = msg.c_str();
  doc["mode"]  = autoMode ? "AUTO" : "MANUAL";
  doc["state"] = STATE_NAME[state];
  doc["up"]    = millis() / 1000;
  publishJson(T_EVENT, doc, false);
}

void publishAck(const char* id, const char* cmd, const char* value, bool ok, const String& msg) {
  JsonDocument doc;
  if (id && id[0]) doc["id"] = id;
  doc["cmd"]   = cmd;
  doc["value"] = value;
  doc["ok"]    = ok;
  doc["msg"]   = msg.c_str();
  doc["mode"]  = autoMode ? "AUTO" : "MANUAL";
  doc["state"] = STATE_NAME[state];
  publishJson(T_ACK, doc, false);
}

// ===================== ACTUATOR =====================
void setPump(bool on) {
  digitalWrite(PIN_RELAY_PUMP, on ? RELAY_ON : RELAY_OFF);
  if (pumpOn != on) {
    stateDirty = true;
    if (on) pumpOnSinceMs = millis();                       // R11 đếm thời gian bơm chạy tay
  }
  pumpOn = on;
}

void setFill(bool on, const char* reason) {
  if (fillOn == on) return;
  digitalWrite(PIN_RELAY_FILL, on ? RELAY_ON : RELAY_OFF);
  fillOn = on;
  stateDirty = true;
  if (on) {                                                 // E1: bắt đầu cửa sổ kiểm tra lên nước
    fillCheckMs    = millis();
    fillCheckLevel = data.levelHasValue ? data.level : NAN;
  }
  Serial.println(reason);
  publishEvent("ACTUATOR", on ? "FILL_ON" : "FILL_OFF", "info", reason);
}

bool tankHasWater() {
  return data.levelHasValue && !data.levelFault && data.level >= LEVEL_DRY;
}

// Bật phun = bật bơm (không còn van phun). Van một chiều sau bơm giữ nước trong ống,
// béc chống nhỏ giọt tự đóng khi áp giảm nên tắt bơm là béc ngừng ra nước.
void sprayStart() {
  if (pumpOn) return;
  if (!tankHasWater()) {
    Serial.println("[R4][CANH BAO] Bồn cạn hoặc cảm biến mực nước lỗi – không bật phun.");
    return;
  }
  setPump(true);
  Serial.println("[ACT] Bật bơm -> đang phun sương");
}

// Dừng phun = tắt bơm
void sprayStop() {
  if (!pumpOn) return;
  setPump(false);
  Serial.println("[ACT] Tắt bơm -> đã dừng phun");
}

bool sprayActive() { return pumpOn; }

// ===================== SENSOR + LỌC NHIỄU =====================
void readDht() {
  float t = dht.readTemperature();
  float h = dht.readHumidity();
  bool valid = !(isnan(t) || isnan(h)) && t > -40 && t < 80 && h >= 0 && h <= 100;

  if (!valid) {
    data.dhtFailCount++;
    if (data.dhtFailCount >= SENSOR_FAIL_MAX) {
      data.dhtFault = true;
      data.dhtHasValue = false;
      dhtBufCount = 0;
      dhtBufIdx = 0;
    }
    return;
  }

  data.dhtFailCount = 0;
  data.dhtFault = false;
  tBuf[dhtBufIdx] = t;
  hBuf[dhtBufIdx] = h;
  dhtBufIdx = (dhtBufIdx + 1) % DHT_AVG_N;
  if (dhtBufCount < DHT_AVG_N) dhtBufCount++;

  float st = 0, sh = 0;
  for (int i = 0; i < dhtBufCount; i++) { st += tBuf[i]; sh += hBuf[i]; }
  data.temp = st / dhtBufCount;
  data.hum  = sh / dhtBufCount;
  data.dhtHasValue = true;
}

void readRain() {
  long sum = 0;
  for (int i = 0; i < RAIN_SAMPLES; i++) sum += analogRead(PIN_RAIN_AO);
  data.rainAo    = sum / RAIN_SAMPLES;
  data.rainDoWet = (digitalRead(PIN_RAIN_DO) == LOW);

  bool wetNow = data.rainDoWet || (data.rainAo < RAIN_AO_WET);
  if (wetNow) { data.rainWetCount++; data.rainDryCount = 0; }
  else        { data.rainDryCount++; data.rainWetCount = 0; }

  if (!data.raining && data.rainWetCount >= RAIN_CONFIRM_COUNT) data.raining = true;
  if (data.raining  && data.rainDryCount >= RAIN_CONFIRM_COUNT) data.raining = false;
  if (data.raining) lastRainMs = millis();

  // E3: DO và AO báo trái nhau (một bên chắc chắn ướt, bên kia chắc chắn khô).
  // Module thật: DO là ngõ ra so sánh của chính AO, nên lệch lâu = hỏng hoặc chỉnh sai biến trở.
  // Xử lý an toàn: wetNow ở trên đã coi là mưa nếu MỘT trong hai báo ướt -> không phun.
  bool mismatch = (data.rainDoWet && data.rainAo > RAIN_AO_DRY) ||
                  (!data.rainDoWet && data.rainAo < RAIN_AO_SOAKED);
  bool bad = rainSensorBad;
  if (!mismatch) {
    rainMismatchOn = false;
    bad = false;
  } else {
    if (!rainMismatchOn) { rainMismatchOn = true; rainMismatchSince = millis(); }
    if (millis() - rainMismatchSince >= RAIN_MISMATCH_MS) bad = true;
  }
  if (bad != rainSensorBad) { rainSensorBad = bad; stateDirty = true; }
}

float readDistanceOnce() {
  digitalWrite(PIN_US_TRIG, LOW);
  delayMicroseconds(2);
  digitalWrite(PIN_US_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_US_TRIG, LOW);
  unsigned long us = pulseIn(PIN_US_ECHO, HIGH, 30000UL);
  if (us == 0) return NAN;
  float d = us * 0.0343f / 2.0f;
  if (d < US_MIN_CM || d > US_MAX_VALID_CM) return NAN;
  return d;
}

void readLevel() {
  float v[US_SAMPLES];
  int n = 0;
  for (int i = 0; i < US_SAMPLES; i++) {
    float d = readDistanceOnce();
    if (!isnan(d)) v[n++] = d;
    delay(10);
  }

  if (n < (US_SAMPLES / 2 + 1)) {
    data.levelFailCount++;
    if (data.levelFailCount >= SENSOR_FAIL_MAX) {
      data.levelFault = true;
      data.levelHasValue = false;
    }
    return;
  }

  for (int i = 1; i < n; i++) {
    float k = v[i]; int j = i - 1;
    while (j >= 0 && v[j] > k) { v[j + 1] = v[j]; j--; }
    v[j + 1] = k;
  }
  data.distCm = v[n / 2];
  float pct = (TANK_EMPTY_DIST_CM - data.distCm) * 100.0f /
              (TANK_EMPTY_DIST_CM - TANK_FULL_DIST_CM);
  data.level = constrain(pct, 0.0f, 100.0f);
#if SIM_TANK
  {
    static float simLevel = NAN;
    static float simSensorCm = NAN;
    static unsigned long simLastMs = 0;
    unsigned long nowMs = millis();
    if (isnan(simLevel) || fabsf(data.distCm - simSensorCm) > SIM_RESYNC_CM) {
      if (!isnan(simLevel)) Serial.printf("[SIM] Thanh trượt HC-SR04 đổi -> đặt lại mực nước %.0f%%\n", data.level);
      simLevel = data.level;
      simSensorCm = data.distCm;
    } else {
      float dt = (nowMs - simLastMs) / 1000.0f;
      if (fillOn) simLevel += SIM_FILL_PCT_PER_S * dt;
      if (pumpOn) simLevel -= SIM_SPRAY_PCT_PER_S * dt;
      simLevel = constrain(simLevel, 0.0f, 100.0f);
    }
    simLastMs = nowMs;
    data.level = simLevel;
    data.distCm = TANK_EMPTY_DIST_CM - simLevel * (TANK_EMPTY_DIST_CM - TANK_FULL_DIST_CM) / 100.0f;
  }
#endif
  data.levelHasValue = true;
  data.levelFailCount = 0;
  data.levelFault = false;
}

void readSensors() {
  readDht();
  readRain();
  readLevel();
}

// ===================== CẢNH BÁO (gửi event khi bắt đầu / kết thúc) =====================
struct Alert {
  const char* code;
  const char* level;
  const char* msgOn;
  const char* msgOff;
  bool active;
};

Alert alerts[] = {
  { "RAIN",        "warning",  "Có mưa – dừng phun",                 "Tạnh mưa",                         false },
  { "TANK_DRY",    "critical", "Bồn cạn – khóa bơm",                 "Bồn đã có nước trở lại",           false },
  { "OVERFLOW",    "warning",  "Bồn sắp tràn – đóng van cấp",        "Hết nguy cơ tràn",                 false },
  { "DHT_FAULT",   "critical", "DHT22 lỗi",                          "DHT22 hoạt động lại",              false },
  { "LEVEL_FAULT", "critical", "Cảm biến mực nước lỗi",              "Cảm biến mực nước hoạt động lại",  false },
  // Tuần 7 – tình huống bất thường
  { "FILL_NO_FLOW","warning",  "Mở van cấp mà bồn không lên nước – đã đóng van, sẽ thử lại",
                               "Hết lỗi cấp nước (nước đã vào bồn hoặc đã mở khóa)",                false },
  { "FILL_LOCK",   "critical", "Cấp nước hỏng 3 lần liền – khóa van cấp, cần kiểm tra nguồn nước",
                               "Đã mở khóa châm bồn",                                              false },
  { "RAIN_SENSOR", "warning",  "Cảm biến mưa DO và AO báo trái nhau – tạm coi là có mưa",
                               "Cảm biến mưa DO và AO khớp trở lại",                               false },
};

// V5.2: danh sách mã cảnh báo đang hiệu lực, gửi kèm bản tin state
void addActiveAlerts(JsonArray arr) {
  for (size_t i = 0; i < sizeof(alerts) / sizeof(alerts[0]); i++)
    if (alerts[i].active) arr.add(alerts[i].code);
}

void checkAlerts() {
  bool cond[] = {
    data.raining,
    data.levelHasValue && !data.levelFault && data.level < LEVEL_DRY,
    data.levelHasValue && !data.levelFault && data.level >= LEVEL_OVERFLOW,
    data.dhtFault,
    data.levelFault,
    fillFailCount > 0,                                      // E1
    fillLocked,                                             // E1
    rainSensorBad,                                          // E3
  };
  bool telSent = false;
  for (size_t i = 0; i < sizeof(alerts) / sizeof(alerts[0]); i++) {
    if (cond[i] == alerts[i].active) continue;
    // Gửi số đo mới ngay trước cảnh báo để tin Telegram/Dashboard kèm đúng số đo lúc xảy ra
    if (!telSent && mqtt.connected()) { publishTelemetry(); lastTelemetry = millis(); telSent = true; }
    alerts[i].active = cond[i];
    stateDirty = true;                                      // V5.2: state mang danh sách cảnh báo mới
    Serial.printf("[ALERT] %s: %s\n", alerts[i].code, cond[i] ? alerts[i].msgOn : alerts[i].msgOff);
    publishEvent(cond[i] ? "ALERT" : "ALERT_CLEAR", alerts[i].code,
                 cond[i] ? alerts[i].level : "info",
                 cond[i] ? alerts[i].msgOn : alerts[i].msgOff);
  }
}

// ===================== ĐIỀU KIỆN LUẬT =====================
bool rainLockActive() {
  return data.raining || (lastRainMs != 0 && millis() - lastRainMs < RAIN_LOCKOUT_MS);
}

bool faultActive(const char** why) {
  if (data.dhtFault)                                { *why = "DHT22 lỗi";             return true; }
  if (data.levelFault)                              { *why = "cảm biến mực nước lỗi"; return true; }
  if (data.levelHasValue && data.level < LEVEL_DRY) { *why = "bồn cạn";               return true; }
  return false;
}

bool faultCleared() {
  return !data.dhtFault && !data.levelFault && data.levelHasValue &&
         data.level >= LEVEL_SPRAY_MIN;
}

bool wantSpray() {
  return data.dhtHasValue && data.levelHasValue && !data.raining &&
         data.temp >= TEMP_ON && data.hum < HUM_ON && data.level >= LEVEL_SPRAY_MIN;
}

bool coolEnough() {
  return data.temp <= TEMP_OFF || data.hum >= HUM_OFF;
}

// ===================== R9 + R10 – CHỌN MỨC PHUN =====================
// Mức theo nhiệt độ hiện tại (đã lọc trung bình), R10 hạ về mức 1 khi bồn thấp
int sprayLevelNow(bool* limited) {
  int lv = 1;
  for (int i = SPRAY_LEVEL_N - 1; i >= 0; i--)
    if (data.temp >= SPRAY_LEVELS[i].tempMin) { lv = i + 1; break; }
  *limited = false;
  if (lv > 1 && data.level < LEVEL_SAVE) { lv = 1; *limited = true; }   // R10
  return lv;
}

String applySprayLevel(int lv, bool limited) {
  curSprayLevel   = lv;
  curSprayLimited = limited;
  curSprayMs = SPRAY_LEVELS[lv - 1].sprayMs;
  curPauseMs = SPRAY_LEVELS[lv - 1].pauseMs;
  String d = String("R9 mức ") + lv + ": phun " + (curSprayMs / 1000) + "s/nghỉ " + (curPauseMs / 1000) + "s";
  if (limited) d += ", R10 bồn < " + String((int)LEVEL_SAVE) + "% nên hạ về mức 1";
  return d;
}

// Chốt mức lúc bắt đầu đợt phun; trả về mô tả để ghi log
String chooseSprayLevel() {
  bool lim;
  int lv = sprayLevelNow(&lim);
  return applySprayLevel(lv, lim);
}

// Trong đợt phun: nhiệt tăng lên mức cao hơn thì nâng mức (kéo dài đợt), không bao giờ hạ giữa đợt.
// Cần vì DHT22 lấy trung bình 3 lần đọc: lúc vừa vượt 32 °C giá trị lọc còn thấp hơn nhiệt thật.
void upgradeSprayLevel() {
  bool lim;
  int lv = sprayLevelNow(&lim);
  if (lv <= curSprayLevel) return;
  String m = String("Nhiệt tăng lên ") + String(data.temp, 1) + "°C -> nâng " + applySprayLevel(lv, lim);
  Serial.printf("[R9] %s\n", m.c_str());
  stateDirty = true;
  publishEvent("RULE", "SPRAY_LEVEL_UP", "info", m);
}

// ===================== STATE MACHINE (AUTO) =====================
void enterState(SysState s, const char* reason) {
  if (s == state) return;
  SysState from = state;
  Serial.printf("[SM] %s -> %s (%s)\n", STATE_NAME[from], STATE_NAME[s], reason);
  state = s;
  stateSinceMs = millis();
  stateDirty = true;

  if (s == ST_SPRAYING) sprayStart();
  else                  sprayStop();

  String msg = String(STATE_NAME[from]) + " -> " + STATE_NAME[s] + " (" + reason + ")";
  publishEvent("STATE", "STATE_CHANGE", s == ST_FAULT ? "critical" : "info", msg);
}

void runStateMachine() {
  const char* why = "";

  if (state != ST_FAULT && faultActive(&why)) {
    enterState(ST_FAULT, why);
    return;
  }

  switch (state) {
    case ST_IDLE:
      if (rainLockActive())  enterState(ST_RAIN_LOCK, "có mưa / vừa tạnh");
      else if (wantSpray()) {
        String why = "R1: nóng và khô; " + chooseSprayLevel();
        enterState(ST_SPRAYING, why.c_str());
      }
      break;

    case ST_SPRAYING:
      if (data.raining)
        enterState(ST_RAIN_LOCK, "R2: có mưa");
      else if (coolEnough())
        enterState(ST_IDLE, data.temp <= TEMP_OFF ? "R1: đã mát" : "R1: đủ ẩm");
      else {
        upgradeSprayLevel();                                    // R9: nâng mức nếu nóng thêm
        if (millis() - stateSinceMs >= curSprayMs)
          enterState(ST_PAUSE, "R9: hết thời gian phun của mức");
      }
      break;

    case ST_PAUSE:
      if (data.raining)
        enterState(ST_RAIN_LOCK, "R2: có mưa");
      else if (millis() - stateSinceMs >= curPauseMs)
        enterState(ST_IDLE, "R9: hết thời gian nghỉ của mức");
      break;

    case ST_RAIN_LOCK:
      if (!rainLockActive()) enterState(ST_IDLE, "hết thời gian khóa sau mưa");
      break;

    case ST_FAULT:
      if (faultCleared()) enterState(ST_IDLE, "hết lỗi");
      break;
  }
}

// ===================== R3 – CHÂM BỒN (AUTO) =====================
void ruleTankFill() {
  if (!data.levelHasValue || data.levelFault) return;
  if (data.level < LEVEL_FILL_ON) {
    if (fillOn || fillLocked) return;                                     // E1: đã khóa châm bồn
    if (fillWaitRetry && millis() - fillFailMs < FILL_RETRY_MS) return;   // E1: đang chờ thử lại
    if (fillWaitRetry) {
      fillWaitRetry = false;
      String why = String("[R3][E1] Thử mở van cấp lại (đã hỏng ") + fillFailCount + "/" + FILL_MAX_TRIES + " lần)";
      setFill(true, why.c_str());
    } else {
      setFill(true, "[R3] Mực nước thấp -> mở van cấp");
    }
  }
  else if (data.level >= LEVEL_FILL_OFF) setFill(false, "[R3] Bồn đầy -> đóng van cấp");
}

// ===================== E1 – GIÁM SÁT CẤP NƯỚC (chạy cả AUTO và MANUAL) =====================
void resetFillFault(const char* why) {
  if (fillFailCount == 0 && !fillLocked && !fillWaitRetry) return;
  fillFailCount = 0;
  fillLocked    = false;
  fillWaitRetry = false;
  stateDirty    = true;
  Serial.printf("[E1] Xóa lỗi cấp nước: %s\n", why);
}

void ruleFillMonitor() {
  if (!fillOn) {
    // Bồn đã đầy bằng cách khác (vd: châm tay) -> không còn lý do giữ lỗi chờ thử lại
    if (fillFailCount && !fillLocked && data.levelHasValue && !data.levelFault && data.level >= LEVEL_FILL_OFF)
      resetFillFault("bồn đã đầy");
    return;
  }
  if (!data.levelHasValue || data.levelFault) return;      // cảm biến lỗi: R4 đã đóng van
  unsigned long now = millis();
  if (isnan(fillCheckLevel)) { fillCheckLevel = data.level; fillCheckMs = now; return; }

  if (data.level - fillCheckLevel >= FILL_MIN_RISE) {      // có nước vào: dời mốc, xóa đếm lỗi
    fillCheckLevel = data.level;
    fillCheckMs    = now;
    if (fillFailCount) resetFillFault("nước đã vào bồn");
    return;
  }
  if (now - fillCheckMs < FILL_CHECK_MS) return;

  fillFailCount++;
  fillFailMs = now;
  stateDirty = true;
  String why = String("[E1] Mở van cấp ") + (FILL_CHECK_MS / 1000) + "s mà bồn tăng " +
               String(data.level - fillCheckLevel, 1) + "% < " + String(FILL_MIN_RISE, 0) + "% (lần " +
               fillFailCount + "/" + FILL_MAX_TRIES + ") -> đóng van, ";
  if (fillFailCount >= FILL_MAX_TRIES) {
    fillLocked = true;
    fillWaitRetry = false;
    why += "KHÓA châm bồn";
  } else {
    fillWaitRetry = true;
    why += String("thử lại sau ") + (FILL_RETRY_MS / 1000) + "s";
  }
  setFill(false, why.c_str());
}

// ===================== R11 – THỜI HẠN LỆNH TAY =====================
void enterAuto() {
  autoMode = true;
  manualHold = false;
  sprayStop();
  state = ST_IDLE;
  stateSinceMs = millis();
  stateDirty = true;
}

void ruleManualLimits() {
  if (autoMode) return;
  unsigned long now = millis();
  if (pumpOn && now - pumpOnSinceMs >= MANUAL_SPRAY_MAX_MS) {
    sprayStop();
    String m = String("[R11] Bơm chạy ở chế độ tay quá ") + (MANUAL_SPRAY_MAX_MS / 1000) + "s -> tự tắt";
    Serial.println(m);
    publishEvent("RULE", "MANUAL_SPRAY_TIMEOUT", "warning", m);
  }
  if (!manualHold && now - manualSinceMs >= MANUAL_TIMEOUT_MS) {
    String m = String("[R11] ") + (MANUAL_TIMEOUT_MS / 1000) + "s không có lệnh tay mới -> tự về AUTO";
    Serial.println(m);
    enterAuto();
    publishEvent("RULE", "MANUAL_TIMEOUT", "info", m);
  }
}

// ===================== R4 – AN TOÀN (luôn chạy) =====================
void ruleSafety() {
  if (data.levelFault) {
    if (sprayActive()) { Serial.println("[R4] Cảm biến mực nước lỗi -> dừng phun"); sprayStop(); }
    setFill(false, "[R4] Cảm biến mực nước lỗi -> đóng van cấp");
    return;
  }
  if (data.levelHasValue && data.level < LEVEL_DRY && pumpOn) {
    Serial.println("[R4] Bồn cạn -> dừng phun");
    sprayStop();
  }
  if (data.levelHasValue && data.level >= LEVEL_OVERFLOW)
    setFill(false, "[R4] Bồn sắp tràn -> đóng van cấp");
}

// ===================== IN TRẠNG THÁI =====================
const char* netLabel() {
  if (netSimDown)                     return "GIẢ LẬP MẤT MẠNG";
  if (WiFi.status() != WL_CONNECTED)  return "MẤT WIFI";
  if (!mqtt.connected())              return "MẤT MQTT";
  return "MQTT OK";
}

void printStatus() {
  Serial.printf("[%s|%s", autoMode ? "AUTO" : "MANUAL", STATE_NAME[state]);
  if (autoMode && (state == ST_SPRAYING || state == ST_PAUSE))
    Serial.printf(" %lus/%lus mức %d", (millis() - stateSinceMs) / 1000,
                  (state == ST_SPRAYING ? curSprayMs : curPauseMs) / 1000, curSprayLevel);
  if (!autoMode) {
    if (manualHold) Serial.print(" giữ");
    else            Serial.printf(" về AUTO sau %lds", manualLeftS());
  }
  if (autoMode && state == ST_RAIN_LOCK && rainLockLeftS() > 0)
    Serial.printf(" còn %lus", rainLockLeftS());
  Serial.print("] ");

  if (data.dhtFault)          Serial.print("DHT22 LỖI | ");
  else if (data.dhtHasValue)  Serial.printf("T=%.1f°C H=%.1f%% | ", data.temp, data.hum);
  else                        Serial.print("DHT22 đang đọc | ");

  Serial.printf("Mưa: AO=%d DO=%s -> %s | ",
                data.rainAo, data.rainDoWet ? "ƯỚT" : "KHÔ",
                data.raining ? "CÓ MƯA" : "KHÔNG MƯA");

  if (data.levelFault)          Serial.print("Bồn=LỖI CẢM BIẾN");
  else if (data.levelHasValue)  Serial.printf("Bồn=%.0f%% (d=%.1fcm)", data.level, data.distCm);
  else                          Serial.print("Bồn=đang đọc");

  Serial.printf(" | Bơm=%s VanCấp=%s", pumpOn ? "ON" : "OFF", fillOn ? "ON" : "OFF");
  if (fillLocked)          Serial.print(" [E1 KHÓA CẤP]");
  else if (fillWaitRetry)  Serial.printf(" [E1 hỏng %d/%d, thử lại sau %lus]", fillFailCount, FILL_MAX_TRIES, fillRetryLeftS());
  if (rainSensorBad)       Serial.print(" [E3 CB MƯA LỆCH]");
  Serial.printf(" | NET=%s\n", netLabel());
}

void printConfig() {
  Serial.println("===== THÔNG SỐ CALIBRATION =====");
  Serial.printf("R1 nhiệt bật/tắt: %.1f / %.1f °C\n", TEMP_ON, TEMP_OFF);
  Serial.printf("R1 ẩm bật/tắt   : %.0f / %.0f %%\n", HUM_ON, HUM_OFF);
  for (int i = 0; i < SPRAY_LEVEL_N; i++)
    Serial.printf("R9 mức %d: T >= %.0f°C -> phun %lus / nghỉ %lus\n", i + 1, SPRAY_LEVELS[i].tempMin,
                  SPRAY_LEVELS[i].sprayMs / 1000, SPRAY_LEVELS[i].pauseMs / 1000);
  Serial.printf("R10 bồn < %.0f%% -> chỉ phun mức 1\n", LEVEL_SAVE);
  Serial.printf("R11 bơm tay tự tắt sau %lus, MANUAL về AUTO sau %lus\n",
                MANUAL_SPRAY_MAX_MS / 1000, MANUAL_TIMEOUT_MS / 1000);
  Serial.printf("E1 van cấp mở %lus phải tăng >= %.0f%%, thử lại sau %lus, khóa sau %d lần\n",
                FILL_CHECK_MS / 1000, FILL_MIN_RISE, FILL_RETRY_MS / 1000, FILL_MAX_TRIES);
  Serial.printf("E3 DO ướt & AO > %d hoặc DO khô & AO < %d kéo dài %lus -> cảnh báo\n",
                RAIN_AO_DRY, RAIN_AO_SOAKED, RAIN_MISMATCH_MS / 1000);
  Serial.printf("R2 AO ướt < %d, xác nhận %d lần, khóa sau mưa %lus\n",
                RAIN_AO_WET, RAIN_CONFIRM_COUNT, RAIN_LOCKOUT_MS / 1000);
  Serial.printf("Bồn: rỗng %.0fcm, đầy %.0fcm\n", TANK_EMPTY_DIST_CM, TANK_FULL_DIST_CM);
  Serial.printf("R3 châm bật/tắt : %.0f / %.0f %%\n", LEVEL_FILL_ON, LEVEL_FILL_OFF);
  Serial.printf("R4 khóa bơm < %.0f%%, phun lại >= %.0f%%, chống tràn >= %.0f%%\n",
                LEVEL_DRY, LEVEL_SPRAY_MIN, LEVEL_OVERFLOW);
  Serial.printf("Lọc: DHT TB %d lần, mưa TB %d mẫu, siêu âm trung vị %d lần, lỗi sau %d lần hỏng\n",
                DHT_AVG_N, RAIN_SAMPLES, US_SAMPLES, SENSOR_FAIL_MAX);
  Serial.printf("Chế độ thời gian: %s\n", DEMO_TIMING ? "DEMO" : "THỰC TẾ");
  Serial.printf("MQTT: %s:%u, topic gốc %s\n", MQTT_HOST, MQTT_PORT,
                T_STATUS.substring(0, T_STATUS.length() - 7).c_str());
}

void printHelp() {
  Serial.println("Lệnh: p1/p0 (bơm = phun), f1/f0 (van cấp), on/off (phun), "
                 "a1/a0 (auto/manual), s (trạng thái), c (thông số), fr (mở khóa châm bồn), "
                 "net0/net1 (giả lập mất/có mạng), log0/log1 (log PUB), h (trợ giúp)");
}

// ===================== XỬ LÝ LỆNH (dùng chung Serial + MQTT) =====================
CmdResult okMsg(const String& m)   { return CmdResult{ true,  m }; }
CmdResult failMsg(const String& m) { return CmdResult{ false, m }; }

// R11: mọi lệnh tay chuyển sang MANUAL và đặt lại đồng hồ hết hạn
void touchManual() {
  autoMode = false;
  manualSinceMs = millis();
  manualHold = cmdHold;            // lệnh có "hold":true (luật R5/R6) -> giữ MANUAL, không tự về AUTO
  stateDirty = true;
}

String manualNote() {
  if (manualHold) return " (giữ MANUAL)";
  return String(" (tự về AUTO sau ") + (MANUAL_TIMEOUT_MS / 1000) + "s)";
}

CmdResult runCommand(String cmd) {
  if (cmd == "a1") {
    enterAuto();
    return okMsg("Chế độ AUTO (bắt đầu từ IDLE)");
  }
  if (cmd == "a0") { touchManual(); return okMsg("Chế độ MANUAL" + manualNote()); }
  if (cmd == "fr") {
    if (!fillLocked && fillFailCount == 0) return okMsg("Không có lỗi cấp nước cần mở khóa");
    resetFillFault("lệnh mở khóa");
    return okMsg("[E1] Đã mở khóa châm bồn");
  }
  if (cmd == "s")  { printStatus(); stateDirty = true; return okMsg("Đã gửi trạng thái"); }
  if (cmd == "c")  { printConfig(); publishConfig();   return okMsg("Đã gửi thông số"); }
  if (cmd == "h")  { printHelp();                      return okMsg("Trợ giúp"); }
  if (cmd == "log0") { mqttLog = false; return okMsg("Tắt log PUB"); }
  if (cmd == "log1") { mqttLog = true;  return okMsg("Bật log PUB"); }
  if (cmd == "net0") {
    netSimDown = true;
    wifiClient.stop();            // ngắt đột ngột -> broker sẽ gửi Last Will "offline"
    return okMsg("Giả lập mất mạng: ngắt MQTT, luật tự động vẫn chạy");
  }
  if (cmd == "net1") {
    netSimDown = false;
    lastMqttTry = 0;
    mqttRetryMs = MQTT_RETRY_MIN_MS;
    return okMsg("Hết giả lập mất mạng, đang kết nối lại");
  }

  // Lệnh điều khiển tay -> chuyển sang MANUAL (R4 vẫn bảo vệ)
  // R11: bơm bật tay tự tắt sau MANUAL_SPRAY_MAX_MS
  String sprayNote = String(", tự tắt sau ") + (MANUAL_SPRAY_MAX_MS / 1000) + "s";
  if (cmd == "p1") {
    touchManual();
    if (!tankHasWater()) return failMsg("[R4] Bồn cạn – không bật bơm");
    setPump(true);
    return okMsg("Bơm ON" + sprayNote + manualNote());
  }
  if (cmd == "p0") { touchManual(); setPump(false); return okMsg("Bơm OFF" + manualNote()); }
  if (cmd == "f1") {
    touchManual();
    if (data.levelFault || !data.levelHasValue) return failMsg("[R4] Cảm biến mực nước lỗi – không mở van cấp");
    if (data.level >= LEVEL_OVERFLOW)           return failMsg("[R4] Bồn sắp tràn – không mở van cấp");
    bool wasLocked = fillLocked || fillFailCount > 0;
    resetFillFault("người vận hành mở van cấp bằng tay");   // E1: coi như đã kiểm tra nguồn nước
    setFill(true, "[CMD] Van cấp ON");
    return okMsg(String(wasLocked ? "[E1] Mở khóa châm bồn, van cấp ON" : "Van cấp ON") + manualNote());
  }
  if (cmd == "f0") { touchManual(); setFill(false, "[CMD] Van cấp OFF"); return okMsg("Van cấp OFF" + manualNote()); }
  if (cmd == "on") {
    touchManual();
    if (!tankHasWater()) return failMsg("[R4] Bồn cạn hoặc cảm biến mực nước lỗi – không bật phun");
    sprayStart();
    if (!pumpOn) return failMsg("Không bật được bơm");
    return okMsg(String("Bật phun (bơm ON") + sprayNote + ")" + manualNote());
  }
  if (cmd == "off") {
    touchManual();
    sprayStop();
    return okMsg("Dừng phun (bơm OFF)" + manualNote());
  }
  return failMsg(String("Lệnh không hợp lệ: ") + cmd);
}

CmdResult handleCommand(String cmd, const char* src) {
  cmd.trim();
  cmd.toLowerCase();
  if (cmd.length() == 0) return failMsg("Lệnh rỗng");
  CmdResult r = runCommand(cmd);
  Serial.printf("[CMD][%s] %s%s\n", src, r.ok ? "" : "TỪ CHỐI: ", r.msg.c_str());
  return r;
}

// ===================== MQTT – NHẬN LỆNH =====================
// 1 = bật, 0 = tắt, -1 = không hiểu
int parseOnOff(JsonVariantConst v) {
  if (v.is<bool>()) return v.as<bool>() ? 1 : 0;
  if (v.is<int>())  return v.as<int>() != 0 ? 1 : 0;
  if (v.is<const char*>()) {
    String t = v.as<const char*>();
    t.trim();
    t.toLowerCase();
    if (t == "on" || t == "1" || t == "true" || t == "auto" || t == "open")     return 1;
    if (t == "off" || t == "0" || t == "false" || t == "manual" || t == "close") return 0;
  }
  return -1;
}

// Đổi lệnh JSON sang lệnh ngắn dùng chung với Serial
String mapCommand(String name, int onoff) {
  name.trim();
  name.toLowerCase();
  if (name == "status") return "s";
  if (name == "config") return "c";
  if (name == "fillreset") return "fr";                    // E1: mở khóa châm bồn
  if (onoff < 0) return "";
  if (name == "mode")  return onoff ? "a1" : "a0";
  if (name == "spray") return onoff ? "on" : "off";
  if (name == "pump")  return onoff ? "p1" : "p0";
  if (name == "fill")  return onoff ? "f1" : "f0";
  return "";
}

void handleMqttCommand(const String& raw) {
  String s = raw;
  s.trim();

  // Cho phép gửi lệnh ngắn dạng chữ để test nhanh (vd: "on", "a1")
  if (!s.startsWith("{")) {
    String low = s; low.toLowerCase();
    if (low.startsWith("net")) { publishAck("", s.c_str(), "", false, "Lệnh net chỉ dùng qua Serial"); return; }
    CmdResult r = handleCommand(s, "MQTT");
    publishAck("", s.c_str(), "", r.ok, r.msg);
    return;
  }

  JsonDocument doc;
  DeserializationError err = deserializeJson(doc, s.c_str());
  if (err) {
    Serial.printf("[CMD][MQTT] JSON lỗi: %s\n", err.c_str());
    publishAck("", "", "", false, String("JSON lỗi: ") + err.c_str());
    return;
  }

  const char* id   = doc["id"]  | "";
  const char* name = doc["cmd"] | "";
  JsonVariantConst v = doc["value"];

  // Tuần 8: ping đo độ trễ khứ hồi – trả ngay, không đổi trạng thái, không in Serial
  if (strcmp(name, "ping") == 0) { publishAck(id, "ping", "", true, "pong"); return; }

  // Tuần 8: lệnh trùng id (QoS 1 giao lại) -> trả kết quả cũ, không thực hiện lại
  if (id[0]) {
    for (int i = 0; i < CMD_MEMO_N; i++) {
      if (cmdMemo[i].id == id) {
        Serial.printf("[CMD][MQTT] Lệnh lặp id=%s – không thực hiện lại\n", id);
        publishAck(id, name, "", cmdMemo[i].ok, cmdMemo[i].msg + " (lệnh lặp – không thực hiện lại)");
        return;
      }
    }
  }

  char valueStr[32] = "";
  if (v.is<const char*>()) snprintf(valueStr, sizeof(valueStr), "%s", v.as<const char*>());
  else if (!v.isNull())    serializeJson(v, valueStr, sizeof(valueStr));

  String legacy = mapCommand(name, parseOnOff(v));
  if (legacy.length() == 0) {
    Serial.printf("[CMD][MQTT] TỪ CHỐI: lệnh không hợp lệ cmd=%s value=%s\n", name, valueStr);
    publishAck(id, name, valueStr, false, "Lệnh hoặc giá trị không hợp lệ");
    return;
  }

  cmdHold = doc["hold"] | false;                           // R11: "hold":true -> giữ MANUAL
  CmdResult r = handleCommand(legacy, "MQTT");
  cmdHold = false;
  if (id[0]) {                                             // Tuần 8: nhớ kết quả theo id
    cmdMemo[cmdMemoNext] = { String(id), r.ok, r.msg };
    cmdMemoNext = (cmdMemoNext + 1) % CMD_MEMO_N;
  }
  publishAck(id, name, valueStr, r.ok, r.msg);
}

void onMqttMessage(char* topic, byte* payload, unsigned int len) {
  String msg;
  msg.reserve(len);
  for (unsigned int i = 0; i < len; i++) msg += (char)payload[i];   // chép ra trước khi publish
  Serial.printf("[SUB] %s %s\n", topic, msg.c_str());
  if (String(topic) == T_CMD) handleMqttCommand(msg);
}

// ===================== MQTT – KẾT NỐI / KẾT NỐI LẠI =====================
bool mqttConnect() {
  Serial.printf("[MQTT] Đang kết nối %s:%u (client %s)...\n", MQTT_HOST, MQTT_PORT, clientId.c_str());
  bool ok = mqtt.connect(clientId.c_str(), nullptr, nullptr,
                         T_STATUS.c_str(), 1, true, "offline");   // Last Will
  if (!ok) {
    mqttRetryMs = mqttRetryMs * 2 > MQTT_RETRY_MAX_MS ? MQTT_RETRY_MAX_MS : mqttRetryMs * 2;
    Serial.printf("[MQTT] Thất bại rc=%d, thử lại sau %lus\n", mqtt.state(), mqttRetryMs / 1000);
    return false;
  }

  mqttRetryMs = MQTT_RETRY_MIN_MS;
  if (everConnected) reconnectCount++;
  everConnected = true;
  mqttWasConnected = true;
  Serial.printf("[MQTT] Đã kết nối (lần kết nối lại: %lu)\n", reconnectCount);

  publishRaw(T_STATUS, "online", true);
  mqtt.subscribe(T_CMD.c_str(), 1);
  Serial.printf("[SUB] Đăng ký %s (QoS 1)\n", T_CMD.c_str());
  publishConfig();
  publishState();
  publishEvent("NET", reconnectCount ? "MQTT_RECONNECTED" : "MQTT_CONNECTED", "info",
               String("Kết nối MQTT, số lần kết nối lại: ") + String(reconnectCount));
  return true;
}

void netTick() {
  if (netSimDown) return;
  unsigned long now = millis();

  if (WiFi.status() != WL_CONNECTED) {
    if (wifiWasConnected) {
      wifiWasConnected = false;
      mqttWasConnected = false;
      Serial.println("[NET] Mất Wi-Fi – luật tự động vẫn chạy tại thiết bị");
    }
    if (now - lastWifiTry >= WIFI_RETRY_MS) {
      lastWifiTry = now;
      Serial.println("[NET] Thử kết nối lại Wi-Fi...");
      WiFi.disconnect();
      WiFi.begin(WIFI_SSID, WIFI_PASS, WIFI_CHANNEL);
    }
    return;
  }

  if (!wifiWasConnected) {
    wifiWasConnected = true;
    Serial.printf("[NET] Wi-Fi OK, IP=%s, RSSI=%d dBm\n", WiFi.localIP().toString().c_str(), WiFi.RSSI());
    lastMqttTry = 0;
    mqttRetryMs = MQTT_RETRY_MIN_MS;
  }

  if (mqtt.connected()) { mqtt.loop(); return; }

  if (mqttWasConnected) {
    mqttWasConnected = false;
    Serial.println("[NET] Mất kết nối MQTT – luật tự động vẫn chạy tại thiết bị");
  }
  if (lastMqttTry != 0 && now - lastMqttTry < mqttRetryMs) return;
  lastMqttTry = now;
  mqttConnect();
}

// ===================== SERIAL =====================
void handleSerial() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (cmdBuffer.length()) handleCommand(cmdBuffer, "SERIAL");
      cmdBuffer = "";
    } else {
      cmdBuffer += c;
    }
  }
}

// ===================== SETUP / LOOP =====================
void setup() {
  Serial.begin(115200);

  digitalWrite(PIN_RELAY_PUMP,  RELAY_OFF);
  digitalWrite(PIN_RELAY_FILL,  RELAY_OFF);
  pinMode(PIN_RELAY_PUMP,  OUTPUT);
  pinMode(PIN_RELAY_FILL,  OUTPUT);

  pinMode(PIN_RAIN_DO, INPUT);
  pinMode(PIN_US_TRIG, OUTPUT);
  pinMode(PIN_US_ECHO, INPUT);

  dht.begin();

  // Topic
  String base = String("phunsuong07/") + GROUP_ID + "/" + DEVICE_ID;
  T_STATUS    = base + "/status";
  T_TELEMETRY = base + "/telemetry";
  T_STATE     = base + "/state";
  T_EVENT     = base + "/event";
  T_CONFIG    = base + "/config";
  T_CMD       = base + "/cmd";
  T_ACK       = base + "/cmd/ack";

  randomSeed(micros());
  clientId = String("ps26-") + GROUP_ID + "-" + String((uint32_t)random(0xFFFFFF), HEX);

  WiFi.mode(WIFI_STA);
  WiFi.setAutoReconnect(true);
  WiFi.begin(WIFI_SSID, WIFI_PASS, WIFI_CHANNEL);
  lastWifiTry = millis();

  mqtt.setServer(MQTT_HOST, MQTT_PORT);
  mqtt.setCallback(onMqttMessage);
  mqtt.setKeepAlive(MQTT_KEEPALIVE_S);
  mqtt.setBufferSize(768);

  Serial.println("=== Dàn phun sương – Firmware V5.2 (Tuần 9: kiểm thử hệ thống) ===");
  Serial.printf("Topic gốc: %s\n", base.c_str());
  printHelp();
  printConfig();
}

void loop() {
  handleSerial();
  netTick();                       // Wi-Fi / MQTT, không chặn luật tự động

  unsigned long now = millis();
  if (now - lastSensorRead >= SENSOR_INTERVAL_MS) {
    lastSensorRead = now;
    readSensors();
    ruleFillMonitor();             // E1: luôn chạy (cả AUTO và MANUAL)
    checkAlerts();
    ruleSafety();                  // R4: luôn chạy
    ruleManualLimits();            // R11: chỉ có tác dụng ở MANUAL
    // R3 chạy ở AUTO và cả khi MANUAL "giữ" (do luật R5 lịch / R6 hạn mức đặt): luật chỉ khóa PHUN,
    // không được làm bồn ngừng tự châm. MANUAL do người bấm (không giữ) thì người tự điều khiển van cấp.
    if (autoMode || manualHold) ruleTankFill();   // R3 (+ thử lại của E1)
    if (autoMode) runStateMachine();              // R1 + R2 + R9 + R10 + FAULT
    printStatus();
  }

  if (mqtt.connected()) {
    if (now - lastTelemetry >= TELEMETRY_MS) { lastTelemetry = now; publishTelemetry(); }
    if (stateDirty || now - lastStatePub >= STATE_HEARTBEAT_MS) publishState();
  }
}
