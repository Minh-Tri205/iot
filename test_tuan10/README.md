# Tuần 10 – Dashboard mới "Smart Misting System"

Thiết kế lại giao diện giám sát và điều khiển trên Node-RED Dashboard 2.0. **Chỉ thay phần giao diện và các node phục vụ Dashboard.**
Topic MQTT, luật R1–R13 / E1–E3, các function xử lý dữ liệu, Telegram và firmware V5.2 giữ nguyên.

## 1. Đã thay đổi gì trong flow

| Node | Thay đổi |
|---|---|
| `ui-template` "Giao diện Smart Misting System" | Viết lại toàn bộ: header navy, 6 thẻ KPI, 3 biểu đồ, bồn nước, bảng điều khiển + ACK, quản lý tự động, Event Log |
| `ui-theme` "Navy – Smart Misting" | Tông navy / xám nhạt |
| function "Dashboard: tổng hợp trạng thái" | Chỉ **đọc** flow context; gửi thêm lịch sử số đo 60 phút, trạng thái MQTT, nhật ký lệnh/ACK, thống kê lệnh, 80 sự kiện gần nhất |
| function "Lệnh từ Dashboard" | Cho phép thêm lệnh `pump` on/off (firmware V5.2 đã có sẵn, R4 vẫn chặn khi bồn cạn) |
| **Mới:** node `status` "Trạng thái kết nối MQTT" + function "Dashboard: trạng thái MQTT" | Hiện trạng thái kết nối MQTT trên header. Node "Nhận từ ESP32" chỉ **thêm 1 dây ra** tới function này |

Mã nguồn giao diện: `dashboard/template.vue`. Flow được ráp tự động từ flow tuần 9 bằng `dashboard/build_flow10.py`.

## 2. Bố cục Dashboard (http://localhost:1880/dashboard/phunsuong)

1. **Header:** SMART MISTING SYSTEM · MQTT Broker · ESP32 Online/Offline · chế độ AUTO/MANUAL · thời gian cập nhật gần nhất. Dưới header là dải cảnh báo đang hiệu lực, có nút "Đã biết – dừng nhắc lại".
2. **Tổng quan (KPI):** Temperature, Humidity (có đồng hồ), Water Level, Rain Status, Pump Status, Valve Status. Thẻ có màu xanh (bình thường), cam (cảnh báo), đỏ (nguy hiểm).
3. **Giám sát môi trường:** 3 biểu đồ đường (nhiệt độ, độ ẩm, mực nước) có đường ngưỡng, khung 10 / 30 / 60 phút và hiện giá trị khi rê chuột. Chỉ vẽ số liệu thật từ `…/telemetry`; khi không nhận được dữ liệu thì đường bị đứt.
4. **Quản lý bồn nước:** bồn mô phỏng có mức nước và 5 ngưỡng 10 / 20 / 30 / 90 / 95 %, van V2, ống ra bơm. Có cảnh báo khi mực nước thấp và nút mở khóa châm bồn (E1).
5. **Điều khiển:** Operating Mode, Misting, Pump, Water Supply. Mỗi khối có trạng thái hiện tại tách khỏi nút bấm.
   - Lệnh bật và đổi chế độ đều có hộp xác nhận.
   - Nút bị khóa khi ESP32 offline, bồn < 10 % hoặc đang khóa bơm, bồn ≥ 95 %. ESP32 vẫn là bên quyết định cuối cùng.
   - Khung **ACK** hiện các trạng thái: đang chờ, đã thực hiện, từ chối, không phản hồi (10 s), kèm độ trễ và 5 lệnh gần nhất.
6. **Event Log:** Thời gian · Loại sự kiện · Nội dung · Nguồn · Mức độ (INFO / WARNING / CRITICAL), lọc được theo mức độ.
7. **Quản lý tự động:** R5 lịch 08:00–18:00, R6 hạn mức phun trong ngày, R3 tự châm nước, R4 bảo vệ bơm, R2 khóa phun khi mưa, kèm R9 / R10 / R8 / E2.

Bố cục tự đổi theo màn hình: desktop (≥ 1360 px, 6 thẻ KPI một hàng), tablet ngang 1024 px, tablet dọc 768 px.

## 3. Triển khai

Đã triển khai sẵn lên Node-RED trên máy (Docker `nodered`) ngày 01/12/2026. Mình áp thay đổi theo tên node và giữ nguyên chat ID Telegram cùng broker `host.docker.internal`. Node-RED tự lưu flow cũ ở file `.backup`.

Cài lại từ đầu trên máy khác:

1. Node-RED 4 + palette `@flowfuse/node-red-dashboard` (đã thử với bản 1.33 và 1.37).
2. Import `flow-phunsuong-tuan10-nhom07.json` → **Replace** → Deploy. Nếu còn tab tuần 9 thì xóa đi vì dùng chung topic.
3. Node broker: Node-RED chạy trong Docker thì đặt `host.docker.internal:1883`; chạy thẳng trên Windows thì đặt `localhost:1883`.
4. Mở node **Cấu hình** → tab On Start → điền `allowedChatIds` (hoặc biến môi trường `TELEGRAM_ALLOWED_IDS`).
5. Chạy Wokwi (VS Code: `pio run` hoặc nút ✓ Build → `F1` → Wokwi: Start Simulator), rồi mở `http://localhost:1880/dashboard/phunsuong`.

### ⚠️ Cần sửa: container Node-RED đang chạy giờ UTC
Nhật ký trên máy ghi 06:45 trong khi giờ thật là 13:45, nên **luật R5 coi 13:45 là ngoài giờ** và giữ ESP32 ở MANUAL. Báo cáo R12 lúc 18 h cũng sẽ lệch 7 giờ.

Cách sửa: tạo lại container với múi giờ Việt Nam, giữ nguyên volume `/data`:
```
docker run -d --name nodered -p 1880:1880 -v <volume-đang-dùng>:/data -e TZ=Asia/Ho_Chi_Minh ... nodered/node-red
```
Trước khi tạo lại, kiểm tra container đang gắn volume nào (`docker inspect nodered`, mục Mounts). Nếu không gắn volume thì flow nằm trong container: cần **Export** flow trước khi xóa container.

## 4. Kết quả kiểm thử

### 4.1 Dashboard mới – 25 / 25 đạt
Môi trường chạy thử gồm firmware V5.2 thật biên dịch chạy trên PC, broker MQTT cục bộ, Node-RED 4 + Dashboard 2.0 1.37, Telegram giả và Chrome bấm nút thật. Script: `e2e/test_dash.py`; kết quả: `evidence/results_dashboard.json`; ảnh: `screenshots_chay_thu/`.

| Mã | Tình huống | Kết quả |
|---|---|---|
| H1 | Header: MQTT đã kết nối, ESP32 Online | Đạt |
| S1 | 36 °C / 40 % → hệ thống phun | Đạt (bơm chạy sau 1,5 s) |
| S2 | Có mưa → dừng phun, R2 "Đang mưa – khóa phun" | Đạt (3,1 s) |
| S3 | Bồn < 10 % → cảnh báo Bồn cạn, Pump "Đang khóa (R4)", nút Bật bơm / Bật phun bị khóa | Đạt |
| S4 | Bồn < 30 % → van cấp V2 tự mở | Đạt |
| S5 | Bồn đạt 90 % → van cấp đóng | Đạt |
| S6 | ESP32 mất kết nối → Offline, banner đỏ, cảnh báo, khóa nút | Đạt (0,8 s) |
| S6b | ESP32 kết nối lại → Online | Đạt |
| C1–C5 | Bật/tắt bơm, mở/đóng van, bật/tắt phun, AUTO: lệnh bật có hộp xác nhận, ACK hiển thị | Đạt (7 ca) |
| C6 | Bấm Hủy trong hộp xác nhận → không gửi lệnh | Đạt |
| C7 | ACK từ chối: /phun_bat khi bồn cạn → "ESP32 từ chối [R4]" | Đạt |
| L1–L2 | Event Log đủ cột, lọc WARNING | Đạt |
| G1–G2 | 3 biểu đồ từ số liệu thật, hiện giá trị khi rê chuột | Đạt |
| J1 | Không có lỗi JavaScript | Đạt |
| RW | 1920 / 1024 / 768 px không tràn ngang | Đạt (3 ca) |

### 4.2 Hồi quy – logic không bị ảnh hưởng
| Bộ test | Kết quả |
|---|---|
| Luật tuần 7 qua Node-RED (S1–S5, S7, S8) | 27 / 27 đạt |
| E2E tuần 8 (S2–S7; S3 viết lại bước bấm nút cho giao diện mới, thêm I2d "khung ACK báo không phản hồi") | 18 / 18 đạt |
| Đối chiếu cảnh báo tuần 9 (I9–I12) | 4 / 4 đạt |
| Firmware V5.2 | Không đổi, kết quả 31 / 31 của tuần 9 vẫn giữ |

### 4.3 Trên máy thật (Docker HiveMQ + Node-RED + Wokwi trong VS Code)
Ảnh trong `screenshots_that/`:
- `00_…`: trước khi bật Wokwi, Dashboard hiện ESP32 Offline, cảnh báo, các thẻ "Chờ dữ liệu".
- `01_…`: toàn trang với số liệu thật (28 °C, 45 %, bồn 75 %, CÓ MƯA vì biến trở mưa đang ở 0), MQTT "Đã kết nối".
- `02–04`: hộp xác nhận Bật bơm; ESP32 trả ACK "Bơm ON" sau **188 ms**; Tắt bơm trả ACK sau **100 ms**.

## 5. Chưa hoàn thiện / lưu ý

1. **Múi giờ container Node-RED** (mục 3): cần sửa trước khi demo. Cho tới khi sửa, R5 luôn coi ban ngày là ngoài giờ.
2. Sáu tình huống mục 4.1 được chạy **tự động trên môi trường chạy thử**. Trên Wokwi thật mới thử số liệu thật, lệnh bơm + ACK và trạng thái offline. Nhóm nên tự kéo cảm biến trong Wokwi để quay video: DHT22 36 °C / 40 %, gạt mưa, HC-SR04 95 cm, gõ `net0`.
3. Lịch sử biểu đồ nằm trong bộ nhớ Node-RED (tối đa 60 phút) nên mất khi Node-RED khởi động lại. Số liệu đầy đủ vẫn ở file CSV.
4. Dashboard chưa có đăng nhập: ai vào được `localhost:1880` đều điều khiển được. Muốn chặn thì bật `adminAuth` / `httpNodeAuth` của Node-RED.
5. Chưa chạy lại ca chạy dài 20 phút (S8 tuần 8) và ca Dashboard cũ của tuần 7 (S6) / tuần 8 (S1). Hai ca Dashboard này đã được thay bằng bộ 25 ca ở mục 4.1.
6. Ảnh chụp trên máy thật có chiều ngang khoảng 1000 px vì chụp qua khung trình duyệt trong app. Bản 1440 px đầy đủ nằm trong `screenshots_chay_thu/`.
7. Script kiểm thử chạy trên Linux/WSL và đang dùng đường dẫn `/home/claude/...`. Muốn chạy lại thì sửa đường dẫn trong `e2e/*.py`.

## 6. Cập nhật 01/12 – nút gạt điều khiển

- 4 khối điều khiển (Chế độ, Phun sương, Bơm, Van cấp V2) đổi thành nút gạt 2 nấc: nấc đang chọn tô màu đặc và có dấu ✓
  (AUTO xanh lá, MANUAL cam, BẬT xanh lá, MỞ xanh dương, TẮT/ĐÓNG xám đậm); nấc còn lại nền xám nhạt, bấm được.
- Khi Node-RED giữ MANUAL, cạnh tiêu đề hiện lý do: "Giữ do hạn mức R6" hoặc "Giữ do ngoài giờ R5".
- Đã đạt hạn mức R6: khóa (🔒) AUTO, BẬT phun, BẬT bơm, vì Node-RED sẽ tắt lại trong vòng 10 s. Luật R6 không đổi.
- Bỏ bớt chữ hướng dẫn: phụ đề các khối điều khiển, chú thích ACK, chú thích biểu đồ, mô tả các dòng R5/R3/R4/R2.
- Kiểm thử lại `e2e/test_dash.py`: 25/25 đạt (chạy với hạn mức 1800 s để các ca bật bơm không bị R6 chặn).

## 7. Cập nhật 01/12 tối – bỏ nút Bơm, giả lập nước trong bồn

- Dashboard: bỏ khối "Bơm" vì trùng chức năng với "Phun sương" (cả hai cùng bật relay bơm GPIO26).
  Khối điều khiển còn 3: Chế độ vận hành, Phun sương (bơm), Van cấp V2. Lệnh MQTT `pump` vẫn còn trong firmware.
- Firmware `src/main.cpp`: thêm `SIM_TANK` (mặc định 1 cho Wokwi). Van V2 mở: mực nước tăng 1,5 %/s;
  bơm chạy: giảm 0,5 %/s. Kéo thanh trượt HC-SR04 (đổi hơn 1,5 cm) thì mực nước lấy lại theo thanh trượt.
  Mạch thật: đặt `#define SIM_TANK 0`. Bản cũ: `backup_truoc_docker/main_v52_truoc_gia_lap_bon.cpp`.
- Bộ chạy thử trên PC (`test_tuan9/sim/build.sh`) biên dịch với `-DSIM_TANK=0`: 31/31 ca firmware vẫn đạt.
- Kiểm tra trên Wokwi thật: mở van 75 % → 92 % rồi R3 tự đóng ở 90 %; phun 92 % → 84 % sau 40 s.
- `e2e/test_dash.py` đổi các ca bấm "Bật bơm" sang "Bật phun": 25/25 đạt.
