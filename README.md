# Đề tài 26 – Dàn phun sương làm mát sân vườn (nhóm 07)

Hệ thống IoT 4 tầng: ESP32 + cảm biến/relay → MQTT (HiveMQ chạy trên Docker ở máy, cổng 1883) → Node-RED → Dashboard 2.0 và Telegram Bot.

## Bản hiện hành (tuần 10)

| File / thư mục | Nội dung |
| --- | --- |
| `src/main.cpp` | Firmware V5.2 (PlatformIO, esp32dev) – không đổi từ tuần 9 |
| `wokwi-web-v5.2/` | Cùng firmware cho wokwi.com: `sketch.ino`, `diagram.json`, `libraries.txt` |
| `diagram.json`, `wokwi.toml`, `platformio.ini` | Sơ đồ mạch Wokwi và cấu hình build trong VS Code |
| `flow-phunsuong-tuan10-nhom07.json` | Flow Node-RED (84 node): luật như tuần 9 + **Dashboard mới "Smart Misting System"** |
| `test_tuan10/` | Dashboard tuần 10: hướng dẫn, kết quả kiểm thử (25 ca + hồi quy), ảnh chụp thật và ảnh chạy thử, mã nguồn giao diện |
| `Test_tuan9_system_test.xlsx`, `test_tuan9/` | Kiểm thử hệ thống tuần 9 (90 ca), video demo nháp |
| `so_do_phun_suong.drawio` | Sơ đồ 4 tầng và mô hình vật lý (bản đầy đủ + bản gọn) |
| `log/` | Node-RED tự ghi: nhật ký CSV, số đo CSV, `phunsuong-state.json` (bộ đếm trong ngày) |

## Chạy nhanh

1. Docker Desktop: container `hivemq` (cổng 1883) và `nodered` (cổng 1880, palette `@flowfuse/node-red-dashboard`).
   Container `nodered` phải có `TZ=Asia/Ho_Chi_Minh`, nếu không lịch R5 và báo cáo R12 sẽ lệch 7 giờ (xem `test_tuan10/README.md`).
2. Biến môi trường của Node-RED: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_ALLOWED_IDS` (hoặc điền `allowedChatIds` trong node Cấu hình).
   Nếu thư mục `log` không ở `D:/Code/IoT/phun-suong-vscode` thì đặt thêm `PHUNSUONG_LOG_DIR`.
3. Node-RED: Import `flow-phunsuong-tuan10-nhom07.json` → Replace → Deploy. Xóa tab tuần 9 nếu còn.
   Node broker: `host.docker.internal:1883` khi Node-RED chạy trong Docker, `localhost:1883` khi chạy thẳng trên Windows.
4. ESP32: VS Code nút ✓ Build (hoặc `pio run`) rồi Wokwi: Start Simulator (ESP32 nối broker Docker qua `host.wokwi.internal:1883`).
   Muốn chạy trên wokwi.com thì dùng 3 file trong `wokwi-web-v5.2/` (broker.hivemq.com) và đặt node broker về `broker.hivemq.com`.
5. Mở `http://localhost:1880/dashboard/phunsuong`; gửi `/ketnoi` cho bot để kiểm tra kết nối.

Không đưa token bot, chat ID hay khóa bản quyền vào file trong thư mục này.

## Bản cũ (chỉ lưu trữ, không dùng khi demo)

`backup_truoc_docker/` (V5.2 + flow tuần 9 dùng broker công cộng, bản main.cpp trước khi giả lập bồn).
Các bản firmware/flow tuần 6–9 và thư mục `wokwi-web-v5`, `wokwi-web-v5.1` đã xoá ngày 04/12 để gọn thư mục.
`Test_tuan5…` đến `Test_tuan8…`, `test_tuan7/`, `test_tuan8/`, các file .docx cũ.
