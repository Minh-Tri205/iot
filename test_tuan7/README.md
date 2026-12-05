# Tuần 7 – Bộ chạy thử tự động

Thư mục này là **minh chứng test** của tuần 7. Không cần nó để chạy Wokwi hay Node-RED.

## Hai lớp kiểm thử

| Lớp | Chạy cái gì | Kết quả |
|---|---|---|
| Firmware | `src/main.cpp` (V5) **thật**, biên dịch chạy trên PC. Cảm biến, relay, Wi-Fi/MQTT và đồng hồ được giả lập trong `sim/harness.cpp`. Dùng thư viện `String` gốc của lõi Arduino-ESP32 và ArduinoJson 7.4.2 | `evidence/firmware/<mã ca>.log`, `evidence/results_fw.json` |
| E2E | Firmware trên chạy theo thời gian thật ↔ broker MQTT cục bộ (aedes) ↔ **Node-RED 4.1 thật** chạy `flow-phunsuong-tuan7-nhom07.json` ↔ Telegram API giả ↔ Dashboard 2.0 mở bằng Chrome | `evidence/e2e/S1…S8/` (log Serial ESP32, nhật ký Node-RED, toàn bộ tin Telegram), `evidence/screenshots/` |

Bảng tổng hợp nằm ở `Test_tuan7_business_rules.xlsx` (thư mục gốc project).

## Chạy lại (Linux hoặc WSL trên Windows)

```bash
# 1. Firmware: cần g++ và ArduinoJson (git clone --branch v7.4.2 https://github.com/bblanchon/ArduinoJson)
cd test_tuan7/sim
ARDUINOJSON_DIR=/duong/dan/ArduinoJson/src ./build.sh ../../src/main.cpp fw_v5
python3 test_firmware.py ./fw_v5 ../evidence

# 2. E2E: cần Node.js, npm i node-red@4 @flowfuse/node-red-dashboard aedes@0.51 socket.io-client,
#    pip install paho-mqtt playwright, Google Chrome. Sửa đường dẫn NR_DIR trong e2e/e2elib.py
cd ../e2e
python3 test_e2e.py ../../flow-phunsuong-tuan7-nhom07.json ../sim/fw_v5 ../evidence
```

Kịch bản firmware viết theo đúng thao tác trên Wokwi: `@t 36` = kéo DHT22 lên 36 °C, `@d 80` = kéo HC-SR04 tới 80 cm,
`@do 0` = gạt công tắc mưa sang ướt, `@ao 800` = vặn biến trở mưa xuống thấp, `@mqtt {...}` = gửi lệnh tới `.../cmd`,
`@run 30` = chờ 30 giây. Dòng không có `@` là gõ vào Serial Monitor (`a1`, `net0`, `fr`…).

## Giới hạn

- Đây là giả lập phần mềm: không thay được việc nhóm chạy lại trên Wokwi + bot Telegram thật (cột vàng trong bảng test).
- Wokwi không mô phỏng nước chảy; bộ giả lập có `@fillrate` để mô phỏng nước vào bồn, trên Wokwi phải kéo HC-SR04 bằng tay.
- Telegram trong E2E là API giả (cùng định dạng `getUpdates` / `sendMessage`), không gửi tin thật.
