# Tuần 9 – Kiểm thử hệ thống (minh chứng)

Thư mục này là **minh chứng test** của tuần 9. Không cần nó để chạy Wokwi hay Node-RED.

## Kết quả

| Bộ test | Số ca | Đạt | Minh chứng |
|---|---|---|---|
| Firmware V5.2 (26 ca tuần 7, 4 ca tuần 8, C5 mới) | 31 | 31 | `evidence/firmware/*.log`, `evidence/results_fw.json` |
| E2E tuần 8, chạy lại trên bản tuần 9 (S1–S8) | 22 | 22 | `evidence/e2e/S1…S8_*`, `evidence/results_e2e8.json`, `evidence/metrics_e2e8.json` |
| Luật tuần 7 qua Node-RED, chạy lại trên bản tuần 9 | 33 | 33 | `evidence/e2e/S*_R…, S*_E…`, `evidence/results_e2e.json` |
| Mới tuần 9: cảnh báo khi đường truyền gián đoạn (I9–I12) | 4 | 4 | `evidence/w9/` (mỗi ca chạy cả bản tuần 8 `_t8` và tuần 9 `_t9`) |

Bản tuần 8 trượt cả 3 ca I9–I11: đó là lỗi đã sửa ở tuần 9 (firmware V5.2 gửi `alerts` trong bản tin state, Node-RED đối chiếu).
I12 giữ cho phần đối chiếu không ghi trùng cảnh báo vừa tới (lỗi thấy 1 lần khi quay video nháp lúc máy bận; đã sửa bằng cách chờ 1,5 s rồi mới đối chiếu).

`demo_nhap_tuan9.mp4` (đã xoá ngày 04/12, có thể tạo lại bằng `video/studio9.py`): video demo **nháp**, quay từ chính hệ thống chạy thử (firmware V5.2 + Node-RED flow tuần 9 + Dashboard thật + Telegram giả)
theo 8 cảnh ở tab "Kịch bản video" của `Test_tuan9_system_test.xlsx`. Khung ESP32 bên trái là bảng mô phỏng, không phải Wokwi;
nhóm phải quay lại trên Wokwi + broker.hivemq.com + bot thật trước tuần 10.

## Chạy lại (Linux hoặc WSL)

```bash
cd test_tuan9/sim
ARDUINOJSON_DIR=/duong/dan/ArduinoJson/src ./build.sh ../../src/main.cpp fw_v52
python3 test_firmware.py ./fw_v52 ../evidence

# cần: npm i node-red@4 @flowfuse/node-red-dashboard aedes@0.51 (trong NR_DIR), pip install paho-mqtt playwright, Google Chrome
cd ../e2e
NR_DIR=/duong/dan/nr python3 test_e2e8.py ../../flow-phunsuong-tuan9-nhom07.json ../sim/fw_v52 ../evidence
NR_DIR=/duong/dan/nr FORCE_DAY=1 python3 test_e2e7.py ../../flow-phunsuong-tuan9-nhom07.json ../sim/fw_v52 ../evidence
# I9–I11 chạy cả bản tuần 8 (đối chứng): cần fw_v51 dựng từ ../../backup_tuan8/main_v51.cpp
(cd ../sim && ./build.sh ../../backup_tuan8/main_v51.cpp fw_v51)
NR_DIR=/duong/dan/nr python3 test_e2e9.py ../evidence/w9
```

## Giới hạn

- Môi trường chạy thử không vào được `broker.hivemq.com`, nên độ trễ là của mạng giả lập 120 ± 60 ms mỗi chiều.
- Telegram là API giả trả lời tức thì; thời gian Telegram thật chưa tính.
- Lịch R5 trong test đặt 0–24 h để kết quả không phụ thuộc giờ chạy; "ban đêm" dùng nút demo.
- Thư mục `nr/` (cấu hình Node-RED tạm của từng lần chạy) đã được bỏ khỏi minh chứng.
