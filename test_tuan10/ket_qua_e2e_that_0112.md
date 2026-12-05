# Kiểm thử end-to-end trên hệ thống thật – 01/12/2026 (18:58–19:02)

Hệ thống: ESP32 trên Wokwi (VS Code, firmware V5.2) → HiveMQ (Docker, 1883) → Node-RED (Docker, TZ=Asia/Ho_Chi_Minh) → Dashboard 2.0.
Cách làm: chỉnh cảm biến trực tiếp trên mạch Wokwi, bấm lệnh trên Dashboard, đọc kết quả trên Dashboard và nhật ký `/phunsuong/log`.
Chuẩn bị: `diagram.json` đặt biến trở mưa `potRain` = 1023 (khô) để AO và DO khớp nhau; bản cũ ở `backup_truoc_docker/diagram_truoc_e2e_0112.json`.

| Mã | Thao tác | Kết quả mong đợi | Kết quả thật (giờ trong nhật ký) | Đánh giá |
|---|---|---|---|---|
| E1 | Bấm AUTO trên Dashboard (ngoài giờ) | Hộp xác nhận có cảnh báo R5, ESP32 trả ACK | 18:58:28 ACK "Chế độ AUTO", 83 ms | Đạt |
| E2 | DHT22 38,8 °C, độ ẩm 32 %, bồn 75 %, không mưa | R1 tự bật phun | 18:58:47 IDLE → SPRAYING (R1); 18:58:50 nâng R9 mức 3 (40 s/10 s); LED bơm sáng | Đạt |
| E3 | Gạt công tắc mưa sang ướt khi đang phun | R2 dừng phun ngay, cảnh báo mưa | 18:59:18 SPRAYING → RAIN_LOCK, bơm OFF, cảnh báo "Có mưa" | Đạt |
| E4 | Tạnh mưa | Khóa thêm 30 s rồi về IDLE | 18:59:34 tạnh → 19:00:18 RAIN_LOCK → IDLE | Đạt |
| E5 | HC-SR04 96 cm (bồn 4 %) | R4 khóa bơm, R3 mở van, cảnh báo bồn cạn, nút BẬT bị khóa | 18:59:44 FAULT, TANK_DRY, FILL_ON; Dashboard khóa nút BẬT | Đạt |
| E6 | HC-SR04 20 cm (bồn 100 %) | R4 đóng và chặn van, cảnh báo sắp tràn | 19:00:12 FILL_OFF, OVERFLOW; nút MỞ van bị khóa | Đạt |
| E7 | Bấm "Bật bơm" trên Dashboard | Hộp xác nhận, ACK, bơm chạy | 19:00:51 ACK "Bơm ON", 111 ms | Đạt |
| E8 | Bơm chạy tới khi vượt 60 s/ngày | R6 tắt bơm, giữ MANUAL, khóa AUTO/BẬT | 19:01:22 DAILY_LIMIT (62 s), spray=off ACK 99 ms; Dashboard "Giữ do hạn mức R6" | Đạt |
| E9 | Dừng mô phỏng Wokwi | Offline qua Last Will, băng đỏ, khóa lệnh | 19:01:52 DEVICE_OFFLINE (khoảng 20 s sau khi dừng) | Đạt |
| E10 | Chạy lại mô phỏng | Online lại, đồng bộ lại luật | 19:02:05 online, DEVICE_REBOOT, gửi lại lệnh giữ MANUAL | Đạt |

Ghi chú:
- Cảnh báo "Nghi rò rỉ" (R8) bật ở E5 và E7 vì kéo thanh trượt làm mực nước nhảy tức thời; trên mô phỏng đây là phản ứng đúng của luật.
- Telegram: nhật ký có báo cáo R12 gửi tới 1 chat lúc 18:53:07; tin cảnh báo cần xem trên điện thoại.
- Sau khi test, bộ đếm R6 hôm nay đã được đặt lại về 0.
