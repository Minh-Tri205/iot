#!/usr/bin/env python3
"""Tạo Test_tuan7_business_rules.xlsx từ kết quả chạy thử (results_fw.json, results_e2e.json)."""
import json, sys
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

EV, OUT = sys.argv[1], sys.argv[2]
fw = json.load(open(f"{EV}/results_fw.json", encoding="utf-8"))
e2e = json.load(open(f"{EV}/results_e2e.json", encoding="utf-8"))

DARK, MUTED = "173A2E", "5F6F67"
F = "Arial"
thin = Side(style="thin", color="C9D6D1")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
HEAD_FILL = PatternFill("solid", fgColor=DARK)
YELLOW = PatternFill("solid", fgColor="FFF2CC")
GREEN = PatternFill("solid", fgColor="E3F4EA")
RED = PatternFill("solid", fgColor="FDE2E1")
BAND = PatternFill("solid", fgColor="F2F7F5")
WRAP = Alignment(wrap_text=True, vertical="top")

wb = Workbook()


def title(ws, t, sub):
    ws["A1"] = t; ws["A1"].font = Font(name=F, bold=True, size=14, color=DARK)
    ws["A2"] = sub; ws["A2"].font = Font(name=F, size=10, color=MUTED)


def header(ws, row, cols, widths):
    for i, (c, w) in enumerate(zip(cols, widths), 1):
        cell = ws.cell(row=row, column=i, value=c)
        cell.font = Font(name=F, bold=True, size=11, color="FFFFFF"); cell.fill = HEAD_FILL
        cell.alignment = Alignment(wrap_text=True, vertical="center"); cell.border = BORDER
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = ws.cell(row=row + 1, column=1)


def rowcells(ws, r, vals, bold_first=False):
    for i, v in enumerate(vals, 1):
        c = ws.cell(row=r, column=i, value=v)
        c.font = Font(name=F, size=10, bold=(bold_first and i == 1)); c.alignment = WRAP; c.border = BORDER


# ------------------------------------------------------------------ 1. Hướng dẫn
ws = wb.active; ws.title = "Hướng dẫn"
title(ws, "Đề tài 26 – Dàn phun sương – Tuần 7: Business rules & abnormal scenarios",
      "Firmware V5 (ESP32) + flow Node-RED Tuần 7. Không thêm linh kiện: diagram.json giữ nguyên như Tuần 6.")
guide = [
    ("Mục tiêu tuần 7", "Theo kế hoạch: tối thiểu 02 automation rule + 01 tình huống bất thường/cảnh báo, có minh chứng test. "
     "Nhóm làm 5 luật nghiệp vụ mới (R9–R13) và 3 tình huống bất thường mới (E1–E3), cộng 3 lỗi của bản cũ đã sửa (xem tab “Lỗi đã sửa”)."),
    ("1. Nạp firmware V5", "Wokwi web: mở project tuần 6 → thay toàn bộ sketch.ino bằng wokwi-web-v5/sketch.ino → Start. "
     "VS Code: src/main.cpp đã là V5 → PlatformIO Build → Wokwi: Start Simulator. Serial in “Firmware V5 (Tuần 7…)” và bảng thông số R9–E3 là đúng bản."),
    ("2. Import flow tuần 7", "Node-RED → menu ☰ → Import → chọn flow-phunsuong-tuan7-nhom07.json → Import. Node-RED báo node đã tồn tại → chọn "
     "“Replace” (thay thế tab tuần 6, giữ nguyên Dashboard và token Telegram) → Deploy. Bản tuần 6 cũ được lưu ở backup_tuan6/."),
    ("3. Đường dẫn log", "Node “Cấu hình” ghi log vào D:/Code/IoT/phun-suong-vscode/log (thư mục mới của project). Để chỗ khác thì sửa dòng logDir "
     "hoặc đặt biến môi trường PHUNSUONG_LOG_DIR."),
    ("4. Thông số demo", "Firmware để DEMO_TIMING 1: thời gian rút ngắn (phun 15–40 s, R11 60/120 s, E1 45/60 s, E3 30 s). Flow: remindS 120 s, "
     "reportHour 18. Bảng “Luật tuần 7” có cả số demo và số thực tế. Khi chạy thật: DEMO_TIMING 0, remindS ~900, dailySprayLimitS ~1800."),
    ("5. Cách giả lập trên Wokwi", "• Nóng/khô: bấm DHT22, kéo nhiệt độ – độ ẩm.  • Bồn: bấm HC-SR04, kéo distance (40 cm = 75 %, 80 cm = 25 %, 95 cm = 6 %). "
     "Wokwi KHÔNG tự đổi mực nước khi van/bơm chạy: muốn “nước vào bồn” thì tự kéo distance giảm dần.  "
     "• Mưa thật: vặn biến trở mưa xuống thấp VÀ gạt công tắc DO.  • Hỏng cảm biến mưa (E3): CHỈ gạt công tắc, hoặc CHỈ vặn biến trở."),
    ("6. Chạy thử của Claude", "Cột “Chạy thử” trong 2 bảng test là kết quả tự động: (a) firmware V5 thật biên dịch chạy trên PC với cảm biến/relay giả lập "
     "(thư mục test_tuan7/sim), (b) E2E: firmware đó nối broker MQTT cục bộ ↔ Node-RED 4 thật chạy flow tuần 7 ↔ Telegram API giả ↔ Dashboard mở bằng Chrome thật. "
     "Log từng ca ở test_tuan7/evidence, ảnh Dashboard ở test_tuan7/evidence/screenshots. Cột vàng: nhóm tự điền khi chạy Wokwi + bot Telegram thật."),
    ("Lưu ý khi demo", "• E1 (mất nước cấp) xảy ra mỗi khi van cấp mở mà nhóm KHÔNG kéo HC-SR04: đó là đúng thiết kế. Demo cấp nước bình thường thì kéo distance giảm dần trong 45 s.\n"
     "• R11: lệnh tay trên Dashboard/Telegram chỉ có hiệu lực 120 s rồi ESP32 tự về AUTO (ban đêm / hết hạn mức thì Node-RED kèm hold:true nên giữ MANUAL).\n"
     "• R13: cảnh báo critical (bồn cạn, lỗi cảm biến, khóa châm bồn, kẹt van, rò rỉ, mất tín hiệu, offline) nhắc lại mỗi 2 phút đến khi gõ /xacnhan hoặc bấm “Đã biết – dừng nhắc lại”."),
]
for i, (a, b) in enumerate(guide, 4):
    ws.cell(row=i, column=1, value=a).font = Font(name=F, bold=True, size=10)
    ws.cell(row=i, column=2, value=b).font = Font(name=F, size=10)
    ws.cell(row=i, column=1).alignment = WRAP; ws.cell(row=i, column=2).alignment = WRAP
ws.column_dimensions["A"].width = 24; ws.column_dimensions["B"].width = 120

# ------------------------------------------------------------------ 2. Luật tuần 7
ws = wb.create_sheet("Luật tuần 7")
title(ws, "Luật nghiệp vụ và tình huống bất thường mới ở tuần 7",
      "Bổ sung cho R1–R4 (ESP32) và R5–R8 (Node-RED). Nguyên tắc chia: việc cần phản ứng ngay/an toàn đặt ở ESP32; việc cần lịch, so sánh theo thời gian dài, hoặc người nhận đặt ở Node-RED.")
cols = ["Mã", "Tên", "Chạy ở", "Kiểu", "Điều kiện", "Hành động", "Thông số demo", "Thông số thực tế", "Vì sao cần / vì sao đặt ở đây"]
header(ws, 4, cols, [7, 22, 11, 16, 44, 46, 22, 22, 46])
rules = [
    ("R9", "Mức phun theo nhiệt độ", "ESP32", "Threshold + state machine",
     "AUTO bắt đầu đợt phun (R1 thỏa). Chọn mức theo nhiệt độ đã lọc: M1 32–35 °C, M2 35–38 °C, M3 ≥ 38 °C. Trong đợt, nhiệt tăng lên mức cao hơn thì nâng mức (không bao giờ hạ giữa đợt)",
     "Mỗi đợt phun/nghỉ dài ngắn theo mức; log STATE_CHANGE ghi “R9 mức x”, nâng mức thì event RULE SPRAY_LEVEL_UP; state gửi sprayLv, sprayS, pauseS",
     "M1 15/20 s · M2 30/15 s · M3 40/10 s", "M1 3/4 ph · M2 5/2 ph · M3 6/1 ph",
     "Nắng gắt cần làm mát nhiều hơn, trời chỉ hơi nóng thì tiết kiệm nước. Nâng mức giữa đợt vì DHT22 lấy trung bình 3 lần đọc: lúc vừa vượt 32 °C giá trị lọc còn thấp hơn nhiệt thật"),
    ("R10", "Tiết kiệm nước khi bồn thấp", "ESP32", "Threshold",
     "Lúc chọn mức R9 mà bồn < 30 % (cũng là ngưỡng mở van cấp R3)", "Hạ về mức 1 dù nhiệt cao; log ghi “R10 bồn < 30% nên hạ về mức 1”; state.sprayLim = true",
     "30 %", "30 % (≈ 408 L)", "Ưu tiên giữ nước trong bồn đến khi châm kịp; tránh chạm 10 % (R4 khóa bơm) giữa đợt"),
    ("R11", "Lệnh tay có thời hạn", "ESP32 (+ Node-RED gắn hold)", "Timeout",
     "Ở MANUAL: (a) bơm chạy ≥ MANUAL_SPRAY_MAX; (b) không có lệnh tay mới ≥ MANUAL_TIMEOUT. Lệnh MQTT có \"hold\":true thì không áp dụng (b)",
     "(a) tự tắt bơm, event RULE MANUAL_SPRAY_TIMEOUT; (b) tự về AUTO, event RULE MANUAL_TIMEOUT. Node-RED tự gắn hold:true cho lệnh của R5 (ban đêm), R6 (hết hạn mức) và mọi lệnh tay lúc ngoài giờ / đã hết hạn mức",
     "60 s / 120 s", "15 ph / 30 ph",
     "Tránh quên tắt bơm hoặc quên trả AUTO sau khi điều khiển từ xa. Sửa luôn lỗi V4.1: chuyển MANUAL giữa đợt phun thì bơm chạy mãi"),
    ("R12", "Báo cáo cuối ngày", "Node-RED → Telegram", "Scheduler",
     "Mỗi phút kiểm tra; đúng giờ reportHour gửi 1 lần/ngày. Lệnh /baocao hoặc nút inject “Demo: gửi báo cáo ngay” gửi bất cứ lúc nào",
     "Tin 📋 BÁO CÁO NGÀY: thời gian phun / hạn mức (%), số đợt phun, nhiệt cao–thấp, độ ẩm thấp nhất, bồn thấp nhất và hiện tại, số cảnh báo theo loại, cảnh báo đang hiệu lực, độ trễ lệnh TB. Log RULE DAILY_REPORT",
     "18 h (= giờ tắt lịch R5)", "18 h",
     "Chủ vườn nắm tình hình cả ngày mà không cần mở Dashboard. Cần dữ liệu cả ngày nên đặt ở Node-RED"),
    ("R13", "Nhắc cảnh báo nghiêm trọng", "Node-RED → Telegram + Dashboard", "Timer + state (đã xác nhận / chưa)",
     "Cảnh báo mức critical còn hiệu lực, chưa ai xác nhận, chưa quá remindMax lần, đã qua remindS từ lần báo trước",
     "Gửi “🔁 NHẮC LẠI (n/3)” tới mọi chat được phép; log RULE ALERT_REMIND. /xacnhan trên Telegram hoặc nút “Đã biết – dừng nhắc lại” trên Dashboard → log ALERT_ACK, dừng nhắc. Hết lỗi vẫn gửi ✅",
     "120 s, tối đa 3 lần", "15 ph, tối đa 3 lần",
     "Một tin cảnh báo dễ bị trôi. Nhắc có giới hạn để không spam; xác nhận cho biết ai đã nhận việc"),
    ("E1", "Mất nước cấp / van cấp không ra nước", "ESP32", "Abnormal – timeout + retry + lockout",
     "Van cấp đang mở (AUTO hoặc tay) mà sau FILL_CHECK bồn tăng < 2 %",
     "Đóng van, ALERT FILL_NO_FLOW (warning), chờ FILL_RETRY rồi R3 thử lại. Hỏng 3 lần liền → ALERT FILL_LOCK (critical), khóa châm bồn. Mở khóa: lệnh tay mở van cấp, nút “Mở khóa châm bồn”, /mokhoacap hoặc {\"cmd\":\"fillreset\"}",
     "45 s · thử lại 60 s · 3 lần", "10 ph · 30 ph · 3 lần",
     "Mất nước máy/khóa tổng đóng/van V2 hỏng thì bơm cấp vô ích và bồn cạn dần. Nước máy ~10 L/ph: 10 ph ≈ 100 L ≈ +8,8 % (từ 30 %), ngưỡng 2 % chừa biên an toàn"),
    ("E2", "Van cấp kẹt mở", "Node-RED (mở rộng R8)", "Abnormal – phân tích xu hướng",
     "Bơm và van cấp đều tắt (theo state) mà mực nước TĂNG ≥ 3 % trong 60 s",
     "ALERT VALVE_STUCK (critical) → Telegram “🚨 NGHI VAN CẤP KẸT MỞ – khóa van tay”; mực nước đứng yên lại → ALERT_CLEAR",
     "3 % / 60 s", "3 % / 60 s",
     "ESP32 đã ra lệnh đóng nhưng không biết van có đóng thật không. Cần so sánh nhiều mẫu theo thời gian và trạng thái van → Node-RED (giống R8 rò rỉ, chiều ngược lại)"),
    ("E3", "Cảm biến mưa báo lệch", "ESP32", "Abnormal – kiểm tra hợp lý (plausibility)",
     "DO báo ướt mà AO > 2500 (khô), hoặc DO khô mà AO < 1000 (rất ướt), kéo dài RAIN_MISMATCH",
     "ALERT RAIN_SENSOR (warning). Trong lúc lệch vẫn coi là CÓ MƯA (một bên báo ướt là không phun) – thiên về an toàn",
     "30 s", "10 ph",
     "Module thật: DO là ngõ so sánh của chính AO, lệch lâu nghĩa là tấm cảm biến bẩn/ướt đọng, dây hỏng hoặc chỉnh sai biến trở"),
    ("R3*", "R3 khi MANUAL “giữ” (sửa)", "ESP32", "Sửa luật cũ",
     "MANUAL do luật R5/R6 đặt (hold = true) và bồn < 30 %", "R3 vẫn tự mở/đóng van cấp; E1 vẫn giám sát",
     "—", "—", "V4.1: ban đêm hoặc hết hạn mức thì bồn không tự châm vì R3 chỉ chạy ở AUTO. Luật lịch/hạn mức chỉ được khóa PHUN"),
    ("R6*", "R6 hạn mức (sửa)", "Node-RED", "Sửa luật cũ",
     "Đã chạm hạn mức mà bơm đang chạy HOẶC thiết bị còn AUTO", "Gửi spray=off kèm hold (≤ 1 lần/10 s)",
     "60 s/ngày", "1800 s/ngày", "Tuần 6: chạm hạn mức đúng lúc bơm vừa tắt cuối đợt thì không gửi lệnh nào, ESP32 phun thêm 1 đợt"),
]
for i, rr in enumerate(rules, 5):
    rowcells(ws, i, rr, bold_first=True)
    if i % 2 == 0:
        for c in range(1, len(cols) + 1):
            ws.cell(row=i, column=c).fill = BAND


# ------------------------------------------------------------------ 3/4. Bảng test
def test_sheet(name, ttl, sub, rows, src_note):
    ws = wb.create_sheet(name)
    title(ws, ttl, sub)
    cols = ["Mã", "Nhóm", "Bước thực hiện (thao tác trên Wokwi / Telegram / Dashboard)", "Kết quả mong đợi",
            "Chạy thử", "Kết quả chạy thử (trích log)", "Kết quả với Wokwi + bot thật", "Ghi chú / ảnh minh chứng"]
    header(ws, 4, cols, [8, 18, 46, 50, 11, 62, 18, 26])
    dv = DataValidation(type="list", formula1='"Đạt,Không đạt,Chưa chạy"', allow_blank=True)
    ws.add_data_validation(dv)
    r = 5
    for x in rows:
        rowcells(ws, r, [x["id"], x["group"], x["steps"], x["expect"], "ĐẠT" if x["ok"] else "KHÔNG ĐẠT",
                         x["actual"], None, src_note(x)])
        ws.cell(row=r, column=5).fill = GREEN if x["ok"] else RED
        ws.cell(row=r, column=5).font = Font(name=F, size=10, bold=True, color="15803D" if x["ok"] else "B91C1C")
        ws.cell(row=r, column=7).fill = YELLOW
        dv.add(ws.cell(row=r, column=7))
        r += 1
    last = r - 1
    r += 1
    ws.cell(row=r, column=4, value="Tổng đạt (chạy thử):").font = Font(name=F, bold=True, size=10)
    ws.cell(row=r, column=5, value=f'=COUNTIF(E5:E{last},"ĐẠT")&"/"&COUNTA(A5:A{last})').font = Font(name=F, bold=True, size=10)
    ws.cell(row=r + 1, column=4, value="Tổng đạt (Wokwi + bot thật):").font = Font(name=F, bold=True, size=10)
    ws.cell(row=r + 1, column=5, value=f'=COUNTIF(G5:G{last},"Đạt")&"/"&COUNTA(A5:A{last})').font = Font(name=F, bold=True, size=10)
    ws.cell(row=r + 2, column=1, value="Cột vàng (G): nhóm chọn Đạt / Không đạt / Chưa chạy khi làm lại trên Wokwi và bot Telegram thật. "
            "Ví dụ đã điền ở dòng đầu tiên để thấy định dạng – xóa nếu chưa chạy.").font = Font(name=F, size=9, italic=True, color=MUTED)
    ws.cell(row=5, column=7, value="Chưa chạy")
    return ws


test_sheet("Test firmware", "Bảng test tuần 7 – Firmware V5 (ESP32): R9, R10, R11, E1, E3 + hồi quy",
           "Chạy thử = firmware V5 thật (src/main.cpp) biên dịch chạy trên PC, cảm biến/relay/MQTT giả lập, đồng hồ ảo. "
           "Mỗi ca bắt đầu: DHT22 28 °C / 45 %, không mưa (AO 3500, DO khô), HC-SR04 40 cm (75 %), AUTO.",
           fw, lambda x: f"test_tuan7/evidence/firmware/{x['id']}.log")
shots = {"D-W7a": "w7_dashboard_phun_muc3.png", "E1-N1": "w7_dashboard_E1_khoa_cham_bon.png",
         "D-W7c": "w7_dashboard_da_xac_nhan.png", "D-W7d": "w7_dashboard_dien_thoai.png"}
scen_dir = {"S1": "S1_E2_van_cap_ket", "S2": "S2_R13_nhac_lai_xac_nhan", "S3": "S3_R13_toi_da_3_lan", "S4": "S4_R12_bao_cao_R6_hold",
            "S5": "S5_R5_dem_hold", "S6": "S6_E1_dashboard", "S7": "S7_E3_R9_Telegram", "S8": "S8_E1_Telegram"}
test_sheet("Test E2E", "Bảng test tuần 7 – End-to-end: ESP32 ↔ MQTT ↔ Node-RED ↔ Telegram / Dashboard",
           "Chạy thử = firmware V5 chạy thời gian thật ↔ broker MQTT cục bộ ↔ Node-RED 4 thật (flow tuần 7) ↔ Telegram API giả ↔ Dashboard 2.0 mở bằng Chrome. "
           "Thông số demo như bảng “Luật tuần 7”. Mỗi kịch bản S1–S8 là một hệ thống riêng khởi động lại từ đầu.",
           e2e, lambda x: f"test_tuan7/evidence/e2e/{scen_dir.get(x['scenario'], '')}/" + (f" · ảnh: screenshots/{shots[x['id']]}" if x["id"] in shots else ""))

# ------------------------------------------------------------------ 5. Lỗi đã sửa + hạn chế
ws = wb.create_sheet("Lỗi đã sửa")
title(ws, "Lỗi phát hiện khi kiểm thử tuần 7 và hạn chế còn lại",
      "Các lỗi “bản cũ” đã chạy lại trên firmware V4.1 / flow tuần 6 để xác nhận trước khi sửa.")
header(ws, 4, ["#", "Hiện tượng", "Nguyên nhân", "Cách sửa ở tuần 7", "Ca test chứng minh"], [5, 46, 46, 46, 22])
bugs = [
    (1, "V4.1: đang phun ở AUTO mà chuyển MANUAL (Dashboard/Telegram “Điều khiển tay”) thì bơm chạy mãi (thử 300 s vẫn ON)",
     "Ở MANUAL state machine dừng, không còn gì tắt bơm", "R11: bơm ở MANUAL tự tắt sau MANUAL_SPRAY_MAX", "R11d"),
    (2, "V4.1: ban đêm (R5) hoặc hết hạn mức (R6) thì bồn không tự châm, bồn 25 % vẫn đóng van",
     "R5/R6 đưa thiết bị về MANUAL; R3 chỉ chạy ở AUTO", "MANUAL “giữ” (hold) do luật đặt vẫn chạy R3 + E1", "R3h, R3m"),
    (3, "Tuần 6: chạm hạn mức R6 đúng lúc bơm vừa tắt cuối đợt thì ESP32 vẫn phun thêm 1 đợt",
     "R6 chỉ gửi lệnh khi state.pump = true", "Gửi spray=off + hold khi bơm chạy HOẶC thiết bị còn AUTO", "R11-N1"),
    (4, "Tuần 6: tin “🪣 BỒN CẠN” ghi “bồn 75 %” (số đo cũ)",
     "Event cảnh báo gửi ngay, telemetry 5 s mới gửi một lần", "ESP32 gửi telemetry ngay trước event khi cảnh báo đổi trạng thái", "R13a"),
    (5, "Trong lúc viết V5: cảnh báo E3 bật ngay thay vì sau 30 s (test E3a/E3b bắt được)",
     "Dùng millis() | 1 làm mốc, khi millis chẵn phép trừ unsigned bị tràn số", "Dùng cờ riêng rainMismatchOn", "E3a, E3b"),
    ("—", "Hạn chế: E1 giả định bơm không hút mạnh hơn nước cấp. Khi vừa cấp vừa phun mức 3 lâu, bồn có thể tăng < 2 %/10 ph dù nước vẫn vào",
     "Không có cảm biến lưu lượng", "Đề xuất: thêm cảm biến lưu lượng YF-S201 trên đường cấp (đo trực tiếp), hoặc chỉ tính E1 khi bơm tắt", "—"),
    ("—", "Hạn chế: E2 và R8 dựa vào state.pump/fill từ ESP32; nếu mất state (mất mạng) thì không phân tích", "Node-RED không đo trực tiếp",
     "Cửa sổ dữ liệu tự xóa khi bơm/van chạy; R7 báo mất tín hiệu", "—"),
    ("—", "Hạn chế: Wokwi không mô phỏng nước chảy, mọi thay đổi mực nước phải kéo HC-SR04 bằng tay", "Giới hạn simulator",
     "Bộ chạy thử trên PC có @fillrate để mô phỏng nước vào; trên Wokwi kéo distance giảm dần", "E1b, E2c"),
]
for i, b in enumerate(bugs, 5):
    rowcells(ws, i, b, bold_first=True)

# ------------------------------------------------------------------ 6. MQTT thay đổi
ws = wb.create_sheet("MQTT thay đổi")
title(ws, "Thay đổi topic / payload ở tuần 7 (topic gốc giữ nguyên phunsuong07/nhom07/garden01)",
      "Chỉ THÊM trường, không đổi trường cũ → Dashboard/Telegram tuần 6 vẫn đọc được.")
header(ws, 4, ["Topic", "Trường / lệnh mới", "Ý nghĩa", "Ví dụ"], [16, 26, 60, 60])
mq = [
    ("…/state", "sprayLv, sprayLim, sprayS, pauseS", "R9/R10: mức phun của đợt gần nhất, có bị hạ do bồn thấp không, thời gian phun/nghỉ của mức", '"sprayLv":3,"sprayLim":false,"sprayS":40,"pauseS":10'),
    ("…/state", "manualLeftS, hold", "R11: số giây nữa tự về AUTO (-1 = AUTO hoặc đang giữ), có đang giữ MANUAL không", '"manualLeftS":87,"hold":false'),
    ("…/state", "fillFails, fillLock, fillRetryS", "E1: số lần cấp nước hỏng liên tiếp, đã khóa châm bồn chưa, còn bao lâu thử lại", '"fillFails":1,"fillLock":false,"fillRetryS":42'),
    ("…/state", "rainSensorOk", "E3: false = DO và AO báo lệch", '"rainSensorOk":true'),
    ("…/config", "levels, levelSave, manSprayMaxS, manTimeoutS, fillCheckS, fillMinRise, fillRetryS, fillMaxTries, rainMismatchS",
     "Thông số R9–E3 để Dashboard hiển thị đúng ngưỡng của firmware", '"levels":[[32,15,20],[35,30,15],[38,40,10]],"manTimeoutS":120'),
    ("…/event", "RULE: SPRAY_LEVEL_UP, MANUAL_SPRAY_TIMEOUT, MANUAL_TIMEOUT", "R9 nâng mức giữa đợt, R11 tự tắt bơm, R11 tự về AUTO", '{"type":"RULE","code":"MANUAL_TIMEOUT","level":"info","msg":"[R11] 120s không có lệnh tay mới -> tự về AUTO"}'),
    ("…/event", "ALERT: FILL_NO_FLOW, FILL_LOCK, RAIN_SENSOR", "E1, E3 (bật ALERT, hết ALERT_CLEAR)", '{"type":"ALERT","code":"FILL_LOCK","level":"critical",…}'),
    ("…/cmd", "\"hold\": true (tùy chọn)", "Lệnh tay kèm hold thì ESP32 giữ MANUAL, không tự về AUTO (R11). Node-RED tự thêm cho R5, R6 và lệnh lúc ngoài giờ/hết hạn mức", '{"id":"nr-R5-…","cmd":"spray","value":"off","hold":true}'),
    ("…/cmd", "cmd \"fillreset\"", "E1: mở khóa châm bồn (Serial: fr)", '{"id":"nr-telegram-…","cmd":"fillreset"}'),
    ("Node-RED", "ALERT VALVE_STUCK; RULE DAILY_REPORT, ALERT_REMIND, ALERT_ACK", "E2, R12, R13 (chỉ trong nhật ký Node-RED, không có topic mới)", "Xem trang /phunsuong/log"),
    ("Telegram", "/xacnhan, /mokhoacap, /baocao", "R13 xác nhận cảnh báo, E1 mở khóa châm bồn, R12 báo cáo hôm nay", "—"),
]
for i, m in enumerate(mq, 5):
    rowcells(ws, i, m, bold_first=True)

for w in wb.worksheets:
    w.sheet_view.zoomScale = 100
wb.save(OUT)
print("Đã ghi", OUT)
