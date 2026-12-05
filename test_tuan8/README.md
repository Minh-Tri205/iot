# Tuần 8 – Bộ chạy thử tích hợp đầu-cuối

Thư mục này là **minh chứng test** của tuần 8. Không cần nó để chạy Wokwi hay Node-RED.

## Chạy thử gồm gì

| Lớp | Chạy cái gì | Kết quả |
|---|---|---|
| Firmware V5.1 | `src/main.cpp` thật, biên dịch chạy trên PC, cảm biến/relay/MQTT giả lập (`sim/`). 26 ca tuần 7 chạy lại + 4 ca mới C1–C4 | `evidence/firmware/*.log`, `evidence/results_fw.json` |
| Tích hợp E2E | Firmware chạy theo thời gian thật ↔ **mạng giả lập** ↔ broker MQTT cục bộ ↔ **Node-RED 4.1 thật** chạy `flow-phunsuong-tuan8-nhom07.json` ↔ Telegram API giả ↔ Dashboard 2.0 trên Chrome | `evidence/e2e/S1…S8/`, `evidence/screenshots/`, `evidence/results_e2e8.json`, `evidence/metrics_e2e8.json` |
| Đối chứng tuần 7 | Cùng điều kiện nhưng dùng flow tuần 7 + firmware V5, để xác nhận lỗi tích hợp có thật trước khi sửa | `evidence/baseline_t7/` |

**Mạng giả lập** (trong `e2e/e2elib.py`, lớp `Device`): trễ 120 ± 60 ms mỗi chiều (gần với Wokwi → broker công cộng),
giữ thứ tự như TCP; khi cần thì bỏ bớt telemetry, chặn hoặc làm chậm lệnh xuống, giao một lệnh hai lần (như QoS 1 gửi lại).
Ngoài ra kịch bản còn tắt/bật broker, khởi động lại Node-RED, "rút điện" ESP32 (không gửi DISCONNECT nên broker phát Last Will) và cho Telegram API trả 502.

Mỗi kịch bản S1–S8 chạy trên một hệ thống riêng. Trong mỗi thư mục có:
`esp32-serial.log` (Serial + mọi bản tin MQTT), `nodered-history.json` (nhật ký Node-RED), `telegram.txt` (mọi tin bot gửi),
`relay-pins.txt` (thời điểm relay bơm/van cấp đổi trạng thái, đến mili giây), `e2e-health.json`, `phunsuong-log.csv`.

## Chạy lại (Linux hoặc WSL)

```bash
cd test_tuan8/sim
ARDUINOJSON_DIR=/duong/dan/ArduinoJson/src ./build.sh ../../src/main.cpp fw_v51
python3 test_firmware.py ./fw_v51 ../evidence

# cần: npm i node-red@4 @flowfuse/node-red-dashboard aedes@0.51 (trong thư mục NR_DIR), pip install paho-mqtt playwright, Google Chrome
cd ../e2e
NR_DIR=/duong/dan/nr python3 test_e2e8.py ../../flow-phunsuong-tuan8-nhom07.json ../sim/fw_v51 ../evidence
```

## Giới hạn

- Không truy cập được `broker.hivemq.com` từ môi trường chạy thử, nên độ trễ ở đây là của mạng giả lập. Độ trễ thật qua Internet nhóm đo lại ở tab "Số đo hiệu năng" của `Test_tuan8_e2e_integration.xlsx`.
- Telegram là API giả trả lời tức thì; thời gian Telegram thật (thường vài trăm ms đến 1–2 s) chưa tính.
- Lịch R5 trong test đặt 0–24 h để kết quả không phụ thuộc giờ chạy; "ban đêm" dùng nút demo.
