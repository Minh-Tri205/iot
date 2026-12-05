#!/usr/bin/env python3
"""Tạo Test_tuan8_e2e_integration.xlsx từ kết quả chạy thử tuần 8."""
import json, sys
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

EV, OUT = sys.argv[1], sys.argv[2]
fw = json.load(open(f"{EV}/results_fw.json", encoding="utf-8"))
e2e = json.load(open(f"{EV}/results_e2e8.json", encoding="utf-8"))
M = json.load(open(f"{EV}/metrics_e2e8.json", encoding="utf-8"))
B = json.load(open(f"{EV}/baseline_t7/baseline_t7.json", encoding="utf-8"))

DARK, MUTED, F = "173A2E", "5F6F67", "Arial"
thin = Side(style="thin", color="C9D6D1")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
HEAD = PatternFill("solid", fgColor=DARK)
YELLOW = PatternFill("solid", fgColor="FFF2CC")
GREEN = PatternFill("solid", fgColor="E3F4EA")
RED = PatternFill("solid", fgColor="FDE2E1")
BAND = PatternFill("solid", fgColor="F2F7F5")
SEC = PatternFill("solid", fgColor="DDF1EC")
WRAP = Alignment(wrap_text=True, vertical="top")
wb = Workbook()


def title(ws, t, sub):
    ws["A1"] = t; ws["A1"].font = Font(name=F, bold=True, size=14, color=DARK)
    ws["A2"] = sub; ws["A2"].font = Font(name=F, size=10, color=MUTED)


def header(ws, row, cols, widths):
    for i, (c, w) in enumerate(zip(cols, widths), 1):
        cell = ws.cell(row=row, column=i, value=c)
        cell.font = Font(name=F, bold=True, size=11, color="FFFFFF"); cell.fill = HEAD
        cell.alignment = Alignment(wrap_text=True, vertical="center"); cell.border = BORDER
        ws.column_dimensions[get_column_letter(i)].width = w
    ws.freeze_panes = ws.cell(row=row + 1, column=1)


def rowcells(ws, r, vals, bold_first=False, fill=None):
    for i, v in enumerate(vals, 1):
        c = ws.cell(row=r, column=i, value=v)
        c.font = Font(name=F, size=10, bold=(bold_first and i == 1)); c.alignment = WRAP; c.border = BORDER
        if fill:
            c.fill = fill


def section(ws, r, text, ncol):
    rowcells(ws, r, [text] + [None] * (ncol - 1), fill=SEC)
    ws.cell(row=r, column=1).font = Font(name=F, size=10, bold=True, color=DARK)


def st(d):
    return f"trung vị {d['p50']} ms · p95 {d['p95']} ms · max {d['max']} ms (n = {d['n']})" if d else "—"


# ------------------------------------------------------------------ 1. Hướng dẫn
ws = wb.active; ws.title = "Hướng dẫn"
title(ws, "Đề tài 26 – Dàn phun sương – Tuần 8: End-to-End Integration (mốc M4)",
      "Firmware V5.1 + flow Node-RED tuần 8. Không đổi linh kiện, wiring, topic gốc. Luật R1–R13, E1–E3 giữ nguyên tuần 7.")
guide = [
    ("Mục tiêu tuần 8", "Theo kế hoạch: ghép toàn hệ thống, kiểm thử luồng hai chiều, xử lý lỗi tích hợp. Deliverable: demo E2E "
     "Sensor → Network → Middleware → Application và Application → Middleware → Device → Actuator. M4: uplink + downlink hoạt động ổn định."),
    ("Đã làm", "• Firmware V5.1: số thứ tự seq trên mọi bản tin gửi lên; chống thực hiện lệnh lặp (QoS 1 giao lại); lệnh ping đo khứ hồi.\n"
     "• Flow tuần 8: chặn lệnh khi ESP32 offline (báo ngay), báo lệnh quá 10 s không phản hồi và phản hồi trễ, đếm bản tin mất, "
     "phát hiện ESP32 khởi động lại, SYNC đồng bộ lại luật lịch, lưu bộ đếm trong ngày qua lần khởi động lại Node-RED, gửi lại tin Telegram khi lỗi mạng.\n"
     "• Theo dõi: thẻ “Kết nối đầu-cuối” trên Dashboard, lệnh Telegram /ketnoi, trang http://localhost:1880/phunsuong/e2e."),
    ("1. Nạp firmware V5.1", "Wokwi web: thay toàn bộ sketch.ino bằng wokwi-web-v5.1/sketch.ino → Start (diagram.json, libraries.txt giữ nguyên). "
     "VS Code: src/main.cpp đã là V5.1. Serial in “Firmware V5.1 (Tuần 8…)” là đúng bản."),
    ("2. Import flow tuần 8", "Node-RED → ☰ → Import → flow-phunsuong-tuan8-nhom07.json → chọn “Replace” → Deploy. Flow tuần 7 vẫn để ở thư mục gốc, firmware V5 lưu ở backup_tuan7/. "
     "Không cần cài thêm palette. Node-RED tự tạo file log/phunsuong-state.json (bộ đếm trong ngày)."),
    ("2b. Chat ID Telegram (QUAN TRỌNG)", "Import “Replace” ghi đè node Cấu hình nên danh sách allowedChatIds về rỗng (tuần 7 cũng vậy). Cách bền: trong "
     "C:\\Users\\<tên máy>\\.node-red\\settings.js thêm 1 dòng cạnh dòng token: process.env.TELEGRAM_ALLOWED_IDS = \"123456789,987654321\"; "
     "rồi chạy lại Node-RED – các lần import sau không phải nhập lại. Cách cũ vẫn được: mở node Cấu hình → tab **On Start** (tuần 8 chuyển cấu hình sang tab này) → allowedChatIds."),
    ("3. Kiểm tra nhanh", "Mở Dashboard: thẻ “Kết nối đầu-cuối” phải báo “Ổn định”, ô Node-RED có số “khứ hồi TB … ms” sau khoảng 30 s (ping). "
     "Telegram: gõ /ketnoi. Nếu thẻ báo “Đứt kết nối”: xem Wokwi còn chạy không, Serial có “MQTT OK” không."),
    ("4. Kịch bản demo M4", "Tab “Kịch bản demo M4”: 12 bước, khoảng 10 phút, mỗi bước ghi rõ ai trình bày, nhìn ở đâu, thấy gì. "
     "Theo phân công: SV1 Sensing/Embedded, SV2 Network/Middleware, SV3 Application – nhưng mỗi người phải giải thích được cả chuỗi."),
    ("5. Chạy thử của Claude", "Broker công cộng broker.hivemq.com không truy cập được từ môi trường chạy thử, nên dùng broker MQTT cục bộ + "
     "mạng giả lập trễ 120 ± 60 ms mỗi chiều (gần với Wokwi → HiveMQ công cộng), có lúc mất bản tin, giao lệnh lặp, chặn lệnh, "
     "khởi động lại broker / Node-RED / ESP32, Telegram API sập. Firmware V5.1 và Node-RED 4 là bản thật; Telegram là API giả; Dashboard mở bằng Chrome thật. "
     "Log từng kịch bản: test_tuan8/evidence/e2e/…, ảnh: test_tuan8/evidence/screenshots."),
    ("Cột vàng", "Nhóm tự điền khi chạy với Wokwi + broker.hivemq.com + bot Telegram thật, đặc biệt tab “Số đo hiệu năng” (độ trễ thật qua Internet)."),
]
for i, (a, b) in enumerate(guide, 4):
    ws.cell(row=i, column=1, value=a).font = Font(name=F, bold=True, size=10)
    ws.cell(row=i, column=2, value=b).font = Font(name=F, size=10)
    ws.cell(row=i, column=1).alignment = WRAP; ws.cell(row=i, column=2).alignment = WRAP
ws.column_dimensions["A"].width = 24; ws.column_dimensions["B"].width = 125

# ------------------------------------------------------------------ 2. Kịch bản demo M4
ws = wb.create_sheet("Kịch bản demo M4")
title(ws, "Kịch bản demo E2E cho mốc M4 (~10 phút)",
      "Chuẩn bị: Wokwi V5.1 đang chạy (DHT22 28 °C / 45 %, HC-SR04 40 cm, không mưa), Node-RED đã Deploy flow tuần 8, Dashboard + Telegram mở sẵn trên máy chiếu.")
cols = ["Bước", "Người trình bày", "Thao tác", "Luồng đi qua các tầng", "Nhìn ở đâu", "Kết quả phải thấy", "Thời gian thấy kết quả (chạy thử)", "Demo thật: đạt?"]
header(ws, 4, cols, [7, 13, 34, 40, 26, 44, 22, 12])
dv = DataValidation(type="list", formula1='"Đạt,Không đạt"', allow_blank=True); ws.add_data_validation(dv)
up_d = M.get("uplink_dashboard_ms"); up_t = M.get("uplink_alert_telegram_ms")
dd = M.get("downlink_dashboard_toast", {}); dr = M.get("downlink_dashboard_relay", {})
tr = M.get("downlink_telegram_relay", {}); tp = M.get("downlink_telegram_reply", {})
steps = [
    ("A. Khởi động – hệ thống đủ 4 tầng", None),
    ("1", "SV1", "Start Wokwi, chỉ Serial Monitor", "Tầng 1 → Tầng 2", "Wokwi Serial",
     "“Firmware V5.1 (Tuần 8…)”, “[NET] … MQTT OK”, dòng [SUB] …/cmd", "~3–5 s sau Start"),
    ("2", "SV2", "Mở Node-RED, chỉ node “Nhận từ ESP32”, “Theo dõi đường truyền (seq)”", "Tầng 2 → Tầng 3", "Node-RED editor",
     "Nhận từ ESP32: connected; node seq hiện “seq … · mất 0/… · khởi động lại 0”", "ngay"),
    ("3", "SV3", "Mở Dashboard /dashboard/phunsuong", "Tầng 3 → Tầng 4", "Dashboard",
     "“Thiết bị online”, số đo chạy; thẻ Kết nối đầu-cuối “Ổn định”, khứ hồi TB vài trăm ms", "≤ 30 s (ping đầu tiên)"),
    ("B. Uplink: Sensor → Network → Middleware → Application", None),
    ("4", "SV1", "Bấm DHT22, kéo 36 °C / 40 %", "Cảm biến → ESP32 (R1, R9) → MQTT event/state → Node-RED → Dashboard",
     "Wokwi (LED bơm), Serial [SM], Dashboard", "Serial: IDLE → SPRAYING, R9 mức 2; LED bơm sáng; Dashboard “Đang phun”, chip “Mức phun 2”",
     f"~2,4 s ESP32 quyết định (lọc DHT); ESP32 → Dashboard {up_d} ms"),
    ("5", "SV1 + SV3", "Vặn biến trở mưa xuống thấp + gạt công tắc mưa", "ESP32 (R2) → MQTT event ALERT RAIN → Node-RED → Telegram + Dashboard",
     "Wokwi, Telegram, Dashboard", "LED bơm tắt; Telegram “🌧 CÓ MƯA – ĐÃ DỪNG PHUN”; dải cảnh báo trên Dashboard", f"ESP32 → Telegram {up_t} ms (chưa tính Telegram thật)"),
    ("6", "SV2", "Mở http://localhost:1880/phunsuong/log", "Tầng 3 lưu vết", "Trình duyệt",
     "Các dòng STATE_CHANGE, ALERT RAIN theo đúng thứ tự thời gian", "ngay"),
    ("C. Downlink: Application → Middleware → Device → Actuator", None),
    ("7", "SV3", "Gạt mưa về khô, DHT22 28 °C. Dashboard bấm “Bật phun”", "Dashboard → Node-RED (CMD) → MQTT …/cmd → ESP32 → relay bơm → cmd/ack → Dashboard",
     "Dashboard, Wokwi, Serial", "LED bơm sáng; Serial [CMD][MQTT]; góc phải “ESP32 đã thực hiện – Bật phun … tự tắt sau 60s”",
     f"bấm → relay {dr.get('p50')} ms; bấm → thông báo {dd.get('p50')} ms (trung vị)"),
    ("8", "SV3", "Telegram gõ /capnuoc_mo rồi /capnuoc_dong", "Telegram → Node-RED → MQTT → ESP32 → relay van cấp → ack → Telegram",
     "Telegram, Wokwi", "LED van cấp sáng/tắt; bot “⏳ Đã gửi…” rồi “✅ ESP32 đã thực hiện … (xx ms)”",
     f"bot nhận → relay {tr.get('p50')} ms; → trả lời {tp.get('p50')} ms"),
    ("9", "SV2", "Telegram /tudong; chỉ nhật ký CMD + ACK có độ trễ", "Ghép lệnh ↔ ack theo id", "/phunsuong/log",
     "Mỗi CMD có ACK cùng mã, ghi “độ trễ … ms”", "ngay"),
    ("D. Lỗi tích hợp – hệ thống xử lý được", None),
    ("10", "SV1 + SV2", "Serial gõ net0 (mất mạng). Dashboard bấm “Bật phun”. Đợi 20 s rồi gõ net1",
     "Broker gửi Last Will → Node-RED đánh dấu offline → chặn lệnh; có mạng lại → online, chạy tiếp",
     "Dashboard, Telegram", "Telegram “🔌 THIẾT BỊ OFFLINE”; Dashboard báo ngay “Không gửi được lệnh – ESP32 đang offline”; net1: “Thiết bị online”, thẻ E2E về “Ổn định”",
     "thông báo chặn < 0,1 s"),
    ("11", "SV3", "Telegram gõ /ketnoi", "Tầng 4 đọc sức khỏe tầng 1–3", "Telegram",
     "Bản tin nhận/mất, khứ hồi TB/p95, lệnh gửi/thực hiện/quá hạn/chặn", "ngay"),
    ("12", "SV2", "(Nếu còn giờ) Bấm “Demo: ngoài giờ”, rồi Stop + Start lại Wokwi (ESP32 khởi động lại)",
     "ESP32 về AUTO → Node-RED thấy seq về 1 (DEVICE_REBOOT) → SYNC gửi lại tắt phun + giữ MANUAL",
     "/phunsuong/log, Dashboard", "Nhật ký: DEVICE_REBOOT, RULE RESYNC “Ngoài giờ mà ESP32 đang AUTO…”; ESP32 về MANUAL (giữ)", "~5 s sau khi online"),
]
r = 5
for s_ in steps:
    if s_[1] is None:
        section(ws, r, s_[0], len(cols))
    else:
        rowcells(ws, r, list(s_) + [None], bold_first=True)
        ws.cell(row=r, column=8).fill = YELLOW; dv.add(ws.cell(row=r, column=8))
    r += 1
ws.cell(row=r + 1, column=1, value="Câu hỏi có thể gặp: Vì sao lệnh bấm lúc ESP32 offline không được gửi? (broker không giữ lệnh cho client clean session; "
        "gửi đi thì mất mà người bấm không biết). Vì sao cần seq? (MQTT QoS 0 không báo mất; seq cho Node-RED biết mất bao nhiêu). "
        "Vì sao chống lệnh lặp? (QoS 1 = giao ít nhất 1 lần, có thể 2 lần).").font = Font(name=F, size=9, italic=True, color=MUTED)


# ------------------------------------------------------------------ 3/4. Bảng test
def test_sheet(name, ttl, sub, rows, note):
    ws = wb.create_sheet(name)
    title(ws, ttl, sub)
    cols = ["Mã", "Nhóm", "Bước thực hiện", "Kết quả mong đợi", "Chạy thử", "Kết quả chạy thử (trích log / số đo)", "Kết quả với Wokwi + broker + bot thật", "Minh chứng"]
    header(ws, 4, cols, [8, 20, 46, 50, 11, 62, 18, 28])
    dv = DataValidation(type="list", formula1='"Đạt,Không đạt,Chưa chạy"', allow_blank=True)
    ws.add_data_validation(dv)
    r = 5
    for x in rows:
        rowcells(ws, r, [x["id"], x["group"], x["steps"], x["expect"], "ĐẠT" if x["ok"] else "KHÔNG ĐẠT", x["actual"], None, note(x)])
        ws.cell(row=r, column=5).fill = GREEN if x["ok"] else RED
        ws.cell(row=r, column=5).font = Font(name=F, size=10, bold=True, color="15803D" if x["ok"] else "B91C1C")
        ws.cell(row=r, column=7).fill = YELLOW; dv.add(ws.cell(row=r, column=7))
        r += 1
    last = r - 1
    r += 1
    ws.cell(row=r, column=4, value="Tổng đạt (chạy thử):").font = Font(name=F, bold=True, size=10)
    ws.cell(row=r, column=5, value=f'=COUNTIF(E5:E{last},"ĐẠT")&"/"&COUNTA(A5:A{last})').font = Font(name=F, bold=True, size=10)
    ws.cell(row=r + 1, column=4, value="Tổng đạt (thật):").font = Font(name=F, bold=True, size=10)
    ws.cell(row=r + 1, column=5, value=f'=COUNTIF(G5:G{last},"Đạt")&"/"&COUNTA(A5:A{last})').font = Font(name=F, bold=True, size=10)
    ws.cell(row=5, column=7, value="Chưa chạy")
    ws.cell(row=r + 2, column=1, value="Cột vàng: chọn Đạt / Không đạt / Chưa chạy. Dòng đầu đã điền “Chưa chạy” làm mẫu.").font = Font(name=F, size=9, italic=True, color=MUTED)


scen_dir = {"S1": "S1_M4_Dashboard_hai_chieu", "S2": "S2_M4_Telegram_hai_chieu", "S3": "S3_I1_I2_offline_quahan",
            "S4": "S4_I3_I4_lap_mat_ban_tin", "S5": "S5_I5_NodeRED_khoi_dong_lai", "S6": "S6_I6_ESP32_khoi_dong_lai",
            "S7": "S7_I7_I8_broker_Telegram", "S8": "S8_chay_dai_20_phut"}
shots = {"D2": "w8_dashboard_sau_12_lenh.png, w8_the_ket_noi_dau_cuoi.png", "I1": "w8_dashboard_lenh_khi_offline.png"}
test_sheet("Test E2E tuần 8", "Bảng test tích hợp đầu-cuối – tuần 8",
           "Chạy thử: firmware V5.1 ↔ mạng giả lập (120 ± 60 ms/chiều) ↔ broker MQTT ↔ Node-RED 4 (flow tuần 8) ↔ Telegram API giả ↔ Dashboard trên Chrome. "
           "Mỗi kịch bản S1–S8 là một hệ thống riêng; lịch R5 đặt 0–24 h, “ban đêm” bằng nút demo.",
           e2e, lambda x: f"test_tuan8/evidence/e2e/{scen_dir.get(x['scenario'], '')}/" + (f" · ảnh {shots[x['id']]}" if x["id"] in shots else ""))
test_sheet("Test firmware V5.1", "Bảng test firmware V5.1 – 4 ca mới (C1–C4) + chạy lại 26 ca tuần 7",
           "Firmware V5.1 thật biên dịch chạy trên PC, cảm biến/relay/MQTT giả lập, đồng hồ ảo.",
           fw, lambda x: f"test_tuan8/evidence/firmware/{x['id']}.log")

# ------------------------------------------------------------------ 5. Số đo hiệu năng
ws = wb.create_sheet("Số đo hiệu năng")
title(ws, "Độ trễ và độ ổn định đo được",
      "Chạy thử: mạng giả lập 120 ± 60 ms mỗi chiều, Telegram API giả (trả lời tức thì). Với broker.hivemq.com và Telegram thật, số đo sẽ lớn hơn – nhóm đo lại ở cột vàng.")
header(ws, 4, ["Đại lượng", "Đo từ → đến", "Chạy thử", "Thật (nhóm đo)", "Cách đo khi chạy thật"], [30, 44, 46, 18, 52])
s8 = M.get("soak", {})
rows = [
    ("Uplink – trạng thái", "ESP32 phát event → Dashboard hiện “Đang phun”", f"{M.get('uplink_dashboard_ms')} ms (gồm 300 ms gộp bản tin của Dashboard)",
     "Quay màn hình Wokwi + Dashboard cạnh nhau, đếm khung hình"),
    ("Uplink – cảnh báo", "ESP32 phát ALERT → Telegram nhận yêu cầu gửi", f"{M.get('uplink_alert_telegram_ms')} ms",
     "So giờ dòng ALERT trên /phunsuong/log với giờ tin Telegram (độ phân giải 1 s)"),
    ("Downlink – Dashboard", "Bấm nút → relay đổi trạng thái", st(M.get("downlink_dashboard_relay")), "Quay màn hình, đếm khung hình từ lúc bấm tới LED Wokwi đổi"),
    ("Downlink – Dashboard", "Bấm nút → hiện “ESP32 đã thực hiện”", st(M.get("downlink_dashboard_toast")), "Đọc số “độ trễ … ms” trong nhật ký ACK"),
    ("Downlink – Telegram", "Bot nhận lệnh → relay đổi", st(M.get("downlink_telegram_relay")), "Đọc “(xx ms)” trong tin ✅ của bot (Node-RED → ESP32 → Node-RED)"),
    ("Downlink – Telegram", "Bot nhận lệnh → gửi “✅ đã thực hiện”", st(M.get("downlink_telegram_reply")), "Như trên; cộng thêm thời gian Telegram thật"),
    ("Khứ hồi ping (chạy dài 20 ph)", "Node-RED → broker → ESP32 → broker → Node-RED",
     f"trung vị {s8.get('rtt', {}).get('p50')} ms · p95 {s8.get('rtt', {}).get('p95')} ms (n = {s8.get('rtt', {}).get('n')})", "Thẻ “Kết nối đầu-cuối” hoặc /ketnoi"),
    ("Mất bản tin (chạy dài 20 ph)", "seq ESP32 → Node-RED (mạng giả lập bỏ 1 % telemetry)",
     f"{s8.get('link', {}).get('lost')}/{(s8.get('link', {}).get('rx') or 0) + (s8.get('link', {}).get('lost') or 0)} ({s8.get('link', {}).get('lossPct')} %)", "Thẻ “Kết nối đầu-cuối”: ô MQTT broker"),
    ("Lệnh có kết quả (chạy dài 20 ph)", "Lệnh Telegram gửi khi online → có ✅/⛔", f"{s8.get('tg_ok')}/{s8.get('tg_cmds')}; quá hạn {s8.get('cmd', {}).get('timeout')}",
     "Thẻ E2E: lệnh gửi / thực hiện / quá hạn"),
    ("Hồi phục khi broker khởi động lại", "Broker chạy lại → Node-RED có dữ liệu mới", f"{M.get('broker_recover_s')} s", "Trên Wokwi: Stop/Start không thay được broker công cộng; bỏ qua nếu không thử được"),
]
for i, rr in enumerate(rows, 5):
    rowcells(ws, i, [rr[0], rr[1], rr[2], None, rr[3]], bold_first=True)
    ws.cell(row=i, column=4).fill = YELLOW

# ------------------------------------------------------------------ 6. Lỗi tích hợp đã sửa
ws = wb.create_sheet("Lỗi tích hợp đã sửa")
title(ws, "Lỗi chỉ lộ ra khi ghép đủ các tầng – đã xác nhận trên bản tuần 7, sửa ở tuần 8",
      "Cột “Bản tuần 7” là kết quả chạy lại flow tuần 7 + firmware V5 trong cùng điều kiện (evidence/baseline_t7).")
header(ws, 4, ["#", "Tình huống", "Bản tuần 7", "Sửa ở tuần 8", "Ca test"], [5, 40, 50, 52, 12])
bugs = [
    (1, "Bấm lệnh khi ESP32 offline", "Lệnh vẫn gửi lên broker rồi mất (ESP32 dùng clean session); Dashboard/Telegram chỉ “đang chờ”, không ai báo",
     "Node-RED chặn ngay, báo “Không gửi được lệnh – ESP32 đang offline”, ghi CMD_BLOCKED", "I1"),
    (2, "Lệnh mất trên đường hoặc ESP32 không trả lời", "Bản ghi chờ bị xóa im lặng sau 60 s", "Quá 10 s: CMD_TIMEOUT + báo người gửi; ack tới muộn: “Phản hồi trễ”", "I2a, I2b"),
    (3, "Broker QoS 1 giao một lệnh 2 lần", "ESP32 thực hiện 2 lần (đặt lại đồng hồ R11…)", "ESP32 nhớ 8 id gần nhất, lệnh trùng chỉ trả lại kết quả cũ", "C3, I3"),
    (4, "Node-RED khởi động lại giữa ngày", B.get("B1", ""), "Lưu bộ đếm ngày ra log/phunsuong-state.json mỗi 30 s, đọc lại khi khởi động", "I5a, I5b"),
    (5, "ESP32 khởi động lại ban đêm (mất điện, Stop/Start Wokwi)", B.get("B2", ""), "Node-RED thấy seq về 1 → DEVICE_REBOOT → SYNC gửi lại tắt phun + giữ MANUAL", "I6a"),
    (6, "Node-RED chạy lúc ngoài giờ / lỡ thời điểm 8 h, 18 h", B.get("B3", ""), "SYNC mỗi phút: ngoài giờ mà AUTO → ép MANUAL; trong giờ mà còn giữ MANUAL → trả AUTO", "I6b"),
    (7, "Telegram API lỗi mạng lúc có cảnh báo", "Tin cảnh báo mất, chỉ có node.warn", "Gửi lại tối đa 3 lần (5 s, 10 s; 429 theo retry_after), hết lượt ghi TG_SEND_FAIL", "I8a, I8b"),
    (8, "Không biết có mất bản tin hay không", "MQTT QoS 0 không báo mất", "seq trên mọi bản tin, Node-RED đếm mất / khởi động lại, hiện trên thẻ E2E", "C1, I4"),
    (9, "Node-RED khởi động lại khi ESP32 đang chạy (phát hiện khi test I5 tuần 8)",
     "Cấu hình chạy bằng inject sau 0,5 s; bản tin retained (status online, state, config) tới trước bị “Phân loại bản tin” bỏ qua → "
     "Node-RED không biết trạng thái ESP32 tới lần gửi kế tiếp. Ở tuần 8 còn làm bộ chặn lệnh offline chặn nhầm, và làm mất phần đang phun của bộ đếm R6 (relay chạy 83 s với hạn mức 60 s)",
     "Cấu hình chuyển sang tab On Start (chạy trước mọi bản tin); nhận dữ liệu trực tiếp từ ESP32 thì coi là online; lưu bộ đếm mỗi 5 s kèm mốc đang phun", "I5a, I5b, I5c"),
]
for i, b in enumerate(bugs, 5):
    rowcells(ws, i, b, bold_first=True)
r = 5 + len(bugs) + 1
ws.cell(row=r, column=1, value="Hạn chế còn lại").font = Font(name=F, bold=True, size=10, color=DARK)
for j, t in enumerate([
    "Broker công cộng: ai biết topic cũng gửi lệnh được. Giảm rủi ro: đổi GROUP_ID riêng; muốn chặt hơn phải dùng broker có tài khoản (HiveMQ Cloud) – không đưa license key vào code/slide.",
    "SYNC chỉ đồng bộ luật lịch R5 (và R6 tự ép lại); khóa châm bồn E1 mất khi ESP32 khởi động lại (ESP32 sẽ thử lại từ đầu).",
    "Số đo độ trễ ở đây là mạng giả lập; độ trễ thật qua Internet nhóm cần đo lại (tab Số đo hiệu năng).",
], r + 1):
    ws.cell(row=j, column=1, value="•"); ws.cell(row=j, column=2, value=t).font = Font(name=F, size=10)
    ws.cell(row=j, column=2).alignment = WRAP

# ------------------------------------------------------------------ 7. MQTT / giao diện thay đổi
ws = wb.create_sheet("Thay đổi giao tiếp")
title(ws, "Thay đổi topic / payload / giao diện ở tuần 8", "Chỉ thêm, không đổi trường cũ: Dashboard/Telegram tuần 7 vẫn đọc được.")
header(ws, 4, ["Nơi", "Mới", "Ý nghĩa", "Ví dụ"], [18, 30, 60, 56])
ch = [
    ("…/telemetry, state, event, cmd/ack, config", "\"seq\"", "Số thứ tự tăng dần, chỉ tăng khi đang kết nối MQTT", '{"temp":28,…,"up":125,"seq":57}'),
    ("…/cmd", "{\"cmd\":\"ping\"}", "ESP32 trả ack “pong” ngay, không đổi trạng thái, không in Serial", '{"id":"nr-ping-…","cmd":"ping"}'),
    ("…/cmd/ack", "“(lệnh lặp – không thực hiện lại)”", "Lệnh trùng id trong 8 lệnh gần nhất", '{"id":"d1","ok":true,"msg":"Van cấp ON … (lệnh lặp – không thực hiện lại)"}'),
    ("Nhật ký Node-RED", "CMD_BLOCKED, CMD_TIMEOUT, ACK “PHẢN HỒI TRỄ”", "Lệnh bị chặn khi offline / quá 10 s / ack tới muộn", "/phunsuong/log"),
    ("Nhật ký Node-RED", "NET SEQ_GAP, EVENT DEVICE_REBOOT, RULE RESYNC, RULE STATE_RESTORE, NET TG_SEND_FAIL", "Mất bản tin, ESP32 khởi động lại, đồng bộ luật, khôi phục bộ đếm, gửi Telegram thất bại", "/phunsuong/log"),
    ("HTTP", "GET /phunsuong/e2e", "Sức khỏe đầu-cuối (JSON): khứ hồi, mất bản tin, thống kê lệnh, Telegram", "http://localhost:1880/phunsuong/e2e"),
    ("Telegram", "/ketnoi", "Sức khỏe đầu-cuối trên điện thoại", "—"),
    ("Dashboard", "Thẻ “Kết nối đầu-cuối”", "Chuỗi ESP32 ⇄ broker ⇄ Node-RED ⇄ Dashboard/Telegram, đèn xanh/vàng/đỏ, biểu đồ khứ hồi 40 lần ping", "—"),
    ("File", "log/phunsuong-state.json", "Bộ đếm trong ngày (R6, R12) – Node-RED tự ghi, không cần sửa", "—"),
]
for i, c in enumerate(ch, 5):
    rowcells(ws, i, c, bold_first=True)

wb.save(OUT)
print("Đã ghi", OUT)
