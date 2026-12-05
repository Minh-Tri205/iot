#!/usr/bin/env python3
"""Tạo Test_tuan9_system_test.xlsx từ kết quả hồi quy tuần 9 (evfinal) + test mới tuần 9 (ev9)."""
import json, sys
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

EV, EV9, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
W8 = sys.argv[4] if len(sys.argv) > 4 else "../test_tuan8/evidence/metrics_e2e8.json"   # số đo tuần 8 để so sánh
fw = json.load(open(f"{EV}/results_fw.json", encoding="utf-8"))
e8 = json.load(open(f"{EV}/results_e2e8.json", encoding="utf-8"))
e7 = json.load(open(f"{EV}/results_e2e.json", encoding="utf-8"))
w9 = json.load(open(f"{EV9}/results_e2e9.json", encoding="utf-8"))
M = json.load(open(f"{EV}/metrics_e2e8.json", encoding="utf-8"))
M8 = json.load(open(W8, encoding="utf-8"))

DARK, MUTED, F = "173A2E", "5F6F67", "Arial"
thin = Side(style="thin", color="C9D6D1")
BORDER = Border(left=thin, right=thin, top=thin, bottom=thin)
HEAD = PatternFill("solid", fgColor=DARK)
YELLOW = PatternFill("solid", fgColor="FFF2CC")
GREEN = PatternFill("solid", fgColor="E3F4EA")
RED = PatternFill("solid", fgColor="FDE2E1")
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
    return f"trung vị {d['p50']} ms · p95 {d['p95']} ms (n = {d['n']})" if d else "—"


SH = {"FW": "Firmware V5.2", "E8": "E2E tuần 8", "E7": "Luật tuần 7 qua Node-RED", "W9": "Test mới tuần 9"}

# ------------------------------------------------------------------ 1. Hướng dẫn
ws = wb.active; ws.title = "Hướng dẫn"
title(ws, "Đề tài 26 – Dàn phun sương – Tuần 9: System Test & Documentation",
      "Firmware V5.2 + flow-phunsuong-tuan9-nhom07.json · nhóm 07")
ws.column_dimensions["A"].width = 30; ws.column_dimensions["B"].width = 100
info = [
    ("Mục tiêu tuần 9", "Kiểm thử toàn hệ thống trên bản cuối, sửa lỗi độ bền, chốt tài liệu. Không thêm tính năng lớn."),
    ("Thay đổi so với tuần 8", "Firmware V5.2: bản tin state có thêm danh sách alerts (cảnh báo đang hiệu lực). Flow tuần 9: node “Đối chiếu cảnh báo với ESP32” bù cảnh báo bị lỡ khi mất mạng hoặc Node-RED khởi động lại."),
    ("Môi trường chạy thử", "Firmware thật biên dịch chạy trên PC (cảm biến, relay, MQTT giả lập) ↔ mạng giả lập 120 ± 60 ms mỗi chiều ↔ broker MQTT cục bộ ↔ Node-RED 4 chạy flow tuần 9 ↔ Telegram API giả ↔ Dashboard trên Chrome. Lịch R5 mở 0–24 h để kết quả không phụ thuộc giờ chạy."),
    ("Các tab", "Ma trận truy vết → mỗi luật/yêu cầu được ca nào kiểm. 4 tab bảng test (hồi quy firmware, E2E tuần 8, luật tuần 7, test mới tuần 9). Số đo hiệu năng. Lỗi đã sửa. Kịch bản video."),
    ("Cột vàng", "Nhóm điền khi chạy lại trên Wokwi + broker.hivemq.com + bot thật: chọn Đạt / Không đạt / Chưa chạy; ô số đo ghi số đo được. Dòng đầu mỗi bảng đã điền “Chưa chạy” làm mẫu."),
    ("Minh chứng", "Thư mục test_tuan9/: firmware/<mã>.log, e2e/<kịch bản>/ (nhật ký Serial, nhật ký Node-RED, tin Telegram, relay-pins.txt), screenshots/, demo_nhap_tuan9.mp4."),
]
for i, (k, v) in enumerate(info, 4):
    rowcells(ws, i, [k, v], bold_first=True)
r = len(info) + 5
ws.cell(row=r, column=1, value="Tổng hợp").font = Font(name=F, bold=True, size=12, color=DARK)
for j, key in enumerate(["FW", "E8", "E7", "W9"], r + 1):
    n = {"FW": len(fw), "E8": len(e8), "E7": len(e7), "W9": len(w9)}[key]
    rowcells(ws, j, [SH[key], f"=COUNTIF('{SH[key]}'!E5:E{4 + n},\"ĐẠT\")&\" / {n} ca đạt (chạy thử)\""], bold_first=True)
tot = r + 5
rowcells(ws, tot, ["Tất cả", "=" + "+".join(f"COUNTIF('{SH[k]}'!E5:E{4 + n},\"ĐẠT\")" for k, n in
                                             [("FW", len(fw)), ("E8", len(e8)), ("E7", len(e7)), ("W9", len(w9))])
                   + f"&\" / {len(fw) + len(e8) + len(e7) + len(w9)} ca đạt\""], bold_first=True)

# ------------------------------------------------------------------ 2. Ma trận truy vết
ws = wb.create_sheet("Ma trận truy vết")
title(ws, "Ma trận truy vết: luật / yêu cầu → ca kiểm thử",
      "Cột “Đạt” đếm trực tiếp trong các tab bảng test (công thức COUNTIFS), nên tự cập nhật khi sửa kết quả.")
header(ws, 4, ["Luật / yêu cầu", "Tầng", "Firmware V5.2", "E2E tuần 8", "Luật tuần 7", "Test mới tuần 9", "Số ca", "Đạt", "Ghi chú"],
       [34, 14, 22, 22, 22, 16, 8, 10, 40])
MATRIX = [
    ("Luật trên ESP32", None),
    ("R1 Làm mát (nhiệt, ẩm, bồn, mưa)", ("ESP32", dict(FW=["R9a", "R9b", "R9c", "REG1"], E8=["U1"]), "")),
    ("R2 Mưa → dừng + khóa", ("ESP32", dict(FW=["REG1", "E3c"], E8=["U2"]), "")),
    ("R3 Châm bồn 30 % / 90 %", ("ESP32", dict(FW=["R3h", "R3m", "E1b"], E7=["E2c"]), "")),
    ("R4 An toàn (cạn, tràn, cảm biến lỗi)", ("ESP32", dict(FW=["REG2", "REG3", "REG5"], E7=["R13a"]), "")),
    ("R9 Mức phun theo nhiệt", ("ESP32", dict(FW=["R9a", "R9b", "R9c", "R9d", "R9e"], E7=["R9-N"]), "")),
    ("R10 Tiết kiệm nước", ("ESP32", dict(FW=["R10a", "R10b"], E7=["R10-N"]), "")),
    ("R11 Lệnh tay có thời hạn", ("ESP32", dict(FW=["R11a", "R11b", "R11c", "R11d"], E7=["R11-N2", "R11-N4", "R11-N5", "R11-N6"]), "")),
    ("E1 Mất nước cấp", ("ESP32", dict(FW=["E1a", "E1b", "E1c", "E1d", "E1e"], E7=["E1-N1", "E1-N2", "E1-N3", "E1-N4"]), "")),
    ("E3 Cảm biến mưa lệch", ("ESP32", dict(FW=["E3a", "E3b", "E3c"], E7=["E3-N1", "E3-N2"]), "")),
    ("Luật trên Node-RED", None),
    ("R5 Lịch hoạt động", ("Node-RED", dict(E8=["I6a", "I6b"], E7=["R11-N3", "R11-N7"]), "")),
    ("R6 Hạn mức phun ngày", ("Node-RED", dict(E8=["I5a", "I5b"], E7=["R11-N1"]), "")),
    ("R7 Mất tín hiệu / offline", ("Node-RED", dict(E8=["I1", "I4"]), "I4: không báo nhầm khi mất 10 % telemetry")),
    ("R8 Nghi rò rỉ", ("Node-RED", {}, "Không có ca hồi quy tuần 9; đã kiểm ở Test_tuan5_middleware.xlsx")),
    ("E2 Van cấp kẹt mở", ("Node-RED", dict(E7=["E2a", "E2b", "E2c"]), "")),
    ("R12 Báo cáo ngày", ("Node-RED", dict(E7=["R12a", "R12b", "R12c"]), "")),
    ("R13 Nhắc cảnh báo nghiêm trọng", ("Node-RED", dict(E7=["R13a", "R13b", "R13c", "R13d", "R13e", "R13f"]), "")),
    ("Tích hợp đầu-cuối", None),
    ("Điều khiển hai chiều Dashboard / Telegram", ("Tầng 3–4", dict(E8=["D1", "D2", "T1", "T2"], E7=["D-W7a", "D-W7b", "D-W7c", "D-W7d", "T-W7a"]), "")),
    ("Phân quyền chat Telegram", ("Tầng 4", dict(E8=["T3"], E7=["T-W7b"]), "")),
    ("seq, đếm mất bản tin", ("Tầng 1–3", dict(FW=["C1", "C2"], E8=["I4", "I4b", "SOAK"]), "")),
    ("Chống lệnh lặp (QoS 1)", ("Tầng 1–3", dict(FW=["C3"], E8=["I3"]), "")),
    ("Lệnh khi offline / quá hạn", ("Tầng 3", dict(FW=["C4"], E8=["I1", "I2a", "I2b"]), "")),
    ("ESP32 tự chạy khi mất mạng", ("Tầng 1", dict(FW=["REG4"]), "")),
    ("Khởi động lại Node-RED / ESP32 / broker", ("Tầng 1–3", dict(E8=["I5a", "I5b", "I5c", "I6a", "I7"]), "")),
    ("Telegram API lỗi", ("Tầng 4", dict(E8=["I8a", "I8b"]), "")),
    ("Đối chiếu cảnh báo (tuần 9)", ("Tầng 1–3", dict(FW=["C5"], W9=["I9", "I10", "I11", "I12"]), "")),
]
NCOL = {"FW": len(fw), "E8": len(e8), "E7": len(e7), "W9": len(w9)}
all_ids = {"FW": {x["id"] for x in fw}, "E8": {x["id"] for x in e8}, "E7": {x["id"] for x in e7}, "W9": {x["id"] for x in w9}}
r = 5
for name, spec in MATRIX:
    if spec is None:
        section(ws, r, name, 9); r += 1; continue
    layer, ids, note = spec
    for k, v in ids.items():
        missing = set(v) - all_ids[k]
        assert not missing, (name, k, missing)
    cols = [", ".join(ids.get(k, [])) or None for k in ["FW", "E8", "E7", "W9"]]
    n = sum(len(v) for v in ids.values())
    if n:
        terms = []
        for k, v in ids.items():
            arr = "{" + ",".join(f'"{x}"' for x in v) + "}"
            last = 4 + NCOL[k]
            terms.append(f"SUMPRODUCT(COUNTIFS('{SH[k]}'!$A$5:$A${last},{arr},'{SH[k]}'!$E$5:$E${last},\"ĐẠT\"))")
        passed = "=" + "+".join(terms)
    else:
        passed = None
    rowcells(ws, r, [name, layer] + cols + [n or None, passed, note or None], bold_first=True)
    if n:
        ws.cell(row=r, column=8).fill = GREEN
    r += 1

# ------------------------------------------------------------------ 3–6. Bảng test


def test_sheet(name, ttl, sub, rows, note, extra=None):
    ws = wb.create_sheet(name)
    title(ws, ttl, sub)
    cols = ["Mã", "Nhóm", "Bước thực hiện", "Kết quả mong đợi", "Chạy thử", "Kết quả chạy thử (trích log / số đo)", "Wokwi + broker + bot thật", "Minh chứng"]
    widths = [9, 20, 46, 50, 11, 62, 16, 30]
    if extra:
        cols.insert(6, extra[0]); widths.insert(6, 46)
    header(ws, 4, cols, widths)
    real = 8 if extra else 7
    dv = DataValidation(type="list", formula1='"Đạt,Không đạt,Chưa chạy"', allow_blank=True)
    ws.add_data_validation(dv)
    r = 5
    for x in rows:
        vals = [x["id"], x["group"], x["steps"], x["expect"], "ĐẠT" if x["ok"] else "KHÔNG ĐẠT", x["actual"]]
        if extra:
            vals.append(extra[1](x))
        vals += [None, note(x)]
        rowcells(ws, r, vals)
        ws.cell(row=r, column=5).fill = GREEN if x["ok"] else RED
        ws.cell(row=r, column=5).font = Font(name=F, size=10, bold=True, color="15803D" if x["ok"] else "B91C1C")
        ws.cell(row=r, column=real).fill = YELLOW; dv.add(ws.cell(row=r, column=real))
        r += 1
    last = r - 1
    rl = get_column_letter(real)
    r += 1
    ws.cell(row=r, column=4, value="Tổng đạt (chạy thử):").font = Font(name=F, bold=True, size=10)
    ws.cell(row=r, column=5, value=f'=COUNTIF(E5:E{last},"ĐẠT")&"/"&COUNTA(A5:A{last})').font = Font(name=F, bold=True, size=10)
    ws.cell(row=r + 1, column=4, value="Tổng đạt (thật):").font = Font(name=F, bold=True, size=10)
    ws.cell(row=r + 1, column=5, value=f'=COUNTIF({rl}5:{rl}{last},"Đạt")&"/"&COUNTA(A5:A{last})').font = Font(name=F, bold=True, size=10)
    ws.cell(row=5, column=real, value="Chưa chạy")
    ws.cell(row=r + 2, column=1, value="Cột vàng: chọn Đạt / Không đạt / Chưa chạy. Dòng đầu đã điền “Chưa chạy” làm mẫu.").font = Font(name=F, size=9, italic=True, color=MUTED)


scen_dir = {"S1": "S1_M4_Dashboard_hai_chieu", "S2": "S2_M4_Telegram_hai_chieu", "S3": "S3_I1_I2_offline_quahan",
            "S4": "S4_I3_I4_lap_mat_ban_tin", "S5": "S5_I5_NodeRED_khoi_dong_lai", "S6": "S6_I6_ESP32_khoi_dong_lai",
            "S7": "S7_I7_I8_broker_Telegram", "S8": "S8_chay_dai_20_phut"}
test_sheet(SH["FW"], "Hồi quy firmware V5.2 – 31 ca (26 ca tuần 7, 4 ca tuần 8, 1 ca mới C5)",
           "Firmware V5.2 thật biên dịch chạy trên PC, cảm biến/relay/MQTT giả lập, đồng hồ ảo.",
           fw, lambda x: f"test_tuan9/firmware/{x['id']}.log")
test_sheet(SH["E8"], "Hồi quy E2E tuần 8 trên bản tuần 9 – 22 ca",
           "Cùng 8 kịch bản S1–S8 của tuần 8, chạy lại trên firmware V5.2 + flow tuần 9; mỗi kịch bản là một hệ thống riêng.",
           e8, lambda x: f"test_tuan9/e2e/{scen_dir.get(x.get('scenario'), '')}/")
test_sheet(SH["E7"], "Hồi quy luật tuần 7 (R9–R13, E1–E3) qua Node-RED – 33 ca",
           "Bộ test tuần 7 chạy lại trên firmware V5.2 + flow tuần 9 (lịch R5 0–24 h).",
           e7, lambda x: "test_tuan9/e2e/ (nhật ký theo nhóm)")
test_sheet(SH["W9"], "Test mới tuần 9: cảnh báo khi đường truyền gián đoạn – 4 ca",
           "Mỗi ca chạy trên bản tuần 9 VÀ trên bản tuần 8 (đối chứng) để chứng minh lỗi có thật và đã sửa.",
           w9, lambda x: "test_tuan9/w9/", extra=("Bản tuần 8 (đối chứng)", lambda x: ("KHÔNG ĐẠT – " if not x["baseline_ok"] else "ĐẠT – ") + x["baseline"]))

# ------------------------------------------------------------------ 7. Số đo hiệu năng
ws = wb.create_sheet("Số đo hiệu năng")
title(ws, "Độ trễ và độ ổn định – bản tuần 9 so với tuần 8",
      "Chạy thử: mạng giả lập 120 ± 60 ms mỗi chiều, Telegram API giả. Với broker.hivemq.com và Telegram thật số đo sẽ lớn hơn – nhóm đo lại ở cột vàng.")
header(ws, 4, ["Đại lượng", "Đo từ → đến", "Tuần 9 (chạy thử)", "Tuần 8 (chạy thử)", "Thật (nhóm đo)"], [30, 44, 40, 40, 18])
s9, s8 = M.get("soak", {}), M8.get("soak", {})


def soak_rows(s):
    lk, rt = s.get("link", {}), s.get("rtt", {})
    return [f"trung vị {rt.get('p50')} ms · p95 {rt.get('p95')} ms (n = {rt.get('n')})",
            f"{lk.get('lost')}/{(lk.get('rx') or 0) + (lk.get('lost') or 0)} ({lk.get('lossPct')} %)",
            f"{s.get('tg_ok')}/{s.get('tg_cmds')}; quá hạn {s.get('cmd', {}).get('timeout')}; lỗi Node-RED {s.get('nodered_errors')}"]


rows = [
    ("Uplink – trạng thái", "ESP32 phát event → Dashboard hiện “Đang phun”", f"{M.get('uplink_dashboard_ms')} ms", f"{M8.get('uplink_dashboard_ms')} ms"),
    ("Uplink – cảnh báo", "ESP32 phát ALERT → Telegram nhận yêu cầu gửi", f"{M.get('uplink_alert_telegram_ms')} ms", f"{M8.get('uplink_alert_telegram_ms')} ms"),
    ("Downlink – Dashboard", "Bấm nút → relay đổi", st(M.get("downlink_dashboard_relay")), st(M8.get("downlink_dashboard_relay"))),
    ("Downlink – Dashboard", "Bấm nút → hiện “ESP32 đã thực hiện”", st(M.get("downlink_dashboard_toast")), st(M8.get("downlink_dashboard_toast"))),
    ("Downlink – Telegram", "Bot nhận lệnh → relay đổi", st(M.get("downlink_telegram_relay")), st(M8.get("downlink_telegram_relay"))),
    ("Downlink – Telegram", "Bot nhận lệnh → gửi “✅ đã thực hiện”", st(M.get("downlink_telegram_reply")), st(M8.get("downlink_telegram_reply"))),
    ("Khứ hồi ping (chạy dài 20 ph)", "Node-RED → ESP32 → Node-RED", soak_rows(s9)[0], soak_rows(s8)[0]),
    ("Mất bản tin (chạy dài 20 ph)", "Theo seq, mạng giả lập bỏ 1 % telemetry", soak_rows(s9)[1], soak_rows(s8)[1]),
    ("Lệnh có kết quả (chạy dài 20 ph)", "Lệnh Telegram gửi khi online", soak_rows(s9)[2], soak_rows(s8)[2]),
    ("Hồi phục khi broker khởi động lại", "Broker chạy lại → Node-RED có dữ liệu mới", f"{M.get('broker_recover_s')} s", f"{M8.get('broker_recover_s')} s"),
]
for i, rr in enumerate(rows, 5):
    rowcells(ws, i, list(rr) + [None], bold_first=True)
    ws.cell(row=i, column=5).fill = YELLOW
ws.cell(row=5, column=5, value="(ví dụ) 850 ms")

# ------------------------------------------------------------------ 8. Lỗi đã sửa
ws = wb.create_sheet("Lỗi đã sửa tuần 7–9")
title(ws, "Lỗi tìm ra bằng kiểm thử và cách sửa", "Mỗi lỗi có ca kiểm thử giữ lại trong bộ hồi quy.")
header(ws, 4, ["Tuần", "Tầng", "Lỗi", "Biểu hiện", "Cách sửa", "Ca giữ lại"], [7, 16, 36, 44, 44, 16])
BUGS = [
    (9, "Node-RED", "Đối chiếu ghi trùng cảnh báo vừa tới", "Khi máy bận, nhánh state chạy xong trước nhánh event → nhật ký có 2 dòng “Bồn cạn” (thấy 1 lần khi quay video nháp, test tự động chưa tái hiện được)", "Chờ 1,5 s rồi đối chiếu với state mới nhất", "I12"),
    (9, "ESP32 + Node-RED", "Cảnh báo mất khi đường truyền gián đoạn", "Bồn cạn lúc mất mạng hoặc Node-RED khởi động lại → Dashboard không hiện cảnh báo", "state.alerts (V5.2) + node Đối chiếu cảnh báo", "I9, I10, I11, C5"),
    (8, "Node-RED", "Bộ đếm R6 về 0 khi khởi động lại", "Vượt hạn mức phun trong ngày", "Lưu phunsuong-state.json mỗi 5 s, tiếp tục đợt đang phun", "I5a, I5b"),
    (8, "ESP32 + Node-RED", "ESP32 khởi động lại ban đêm về AUTO", "Bơm chạy 54,9 s trong 75 s ngoài giờ", "DEVICE_REBOOT theo seq + SYNC gửi lại R5", "I6a"),
    (8, "Node-RED", "Node-RED bật ban đêm không gửi R5", "Bơm chạy 54,5 s, không có lệnh MANUAL", "SYNC khi online và mỗi phút", "I6b"),
    (8, "Node-RED", "Mất bản tin retained lúc khởi động", "Cấu hình nạp sau 0,5 s, bản tin đến trước bị bỏ", "Cấu hình chuyển sang tab On Start", "I5c"),
    (8, "Node-RED", "Lệnh im lặng khi ESP32 offline", "Người dùng không biết lệnh không tới", "CMD_BLOCKED, CMD_TIMEOUT 10 s, báo ack trễ", "I1, I2a, I2b"),
    (8, "ESP32", "Lệnh QoS 1 giao lại bị thực hiện 2 lần", "Van cấp bật/tắt lặp", "Nhớ 8 id lệnh gần nhất", "C3, I3"),
    (8, "Node-RED", "Import → Replace xóa allowedChatIds", "Bot từ chối cả chủ", "Biến môi trường TELEGRAM_ALLOWED_IDS", "T3"),
    (7, "ESP32", "Trung bình DHT chọn sai mức phun", "Nhiệt tăng giữa đợt vẫn giữ mức thấp", "upgradeSprayLevel (SPRAY_LEVEL_UP)", "R9d"),
    (7, "ESP32", "Bơm chạy mãi ở MANUAL", "Quên tắt là cạn bồn", "R11 tự tắt bơm + tự về AUTO", "R11a, R11d"),
    (7, "ESP32", "R3 không châm bồn khi MANUAL giữ", "Ban đêm bồn cạn dần", "R3 chạy cả ở MANUAL giữ", "R3h"),
    (7, "Node-RED", "R6 đạt hạn đúng cuối đợt vẫn chạy thêm 1 đợt", "Vượt hạn mức 1 đợt", "Xét hạn mức cả khi bơm vừa tắt", "R11-N1"),
    (7, "ESP32", "E3: millis() | 1 tràn số không dấu", "Cảnh báo lệch cảm biến mưa sai thời điểm", "Dùng cờ riêng", "E3a, E3b"),
    (7, "ESP32", "Tin cảnh báo dùng số đo mực nước cũ", "Tin “bồn cạn” ghi % của lần đo trước", "Đọc mức mới trước khi soạn tin", "REG2"),
]
for i, b in enumerate(BUGS, 5):
    rowcells(ws, i, list(b))

# ------------------------------------------------------------------ 9. Kịch bản video
ws = wb.create_sheet("Kịch bản video")
title(ws, "Kịch bản video demo (~5 phút) – bản nháp: test_tuan9/demo_nhap_tuan9.mp4",
      "Bản nháp dựng từ môi trường chạy thử; nhóm quay lại trên Wokwi + broker.hivemq.com + bot thật trước tuần 10.")
header(ws, 4, ["Cảnh", "Thời lượng", "Người làm", "Thao tác", "Phải thấy trên màn hình", "Quay thật: đạt?"], [24, 12, 12, 46, 52, 14])
SC = [
    ("1. Giới thiệu", "0:00–0:30", "SV1", "Chỉ sơ đồ 4 tầng và mạch Wokwi", "Tên đề tài, nhóm, 4 tầng"),
    ("2. Khởi động", "0:30–1:00", "SV2", "Start Wokwi, mở Dashboard, Telegram /trangthai", "Serial “Firmware V5.2”, Dashboard online, bot trả trạng thái"),
    ("3. Tự động làm mát", "1:00–1:45", "SV1", "DHT22 lên 36 °C / 40 %", "LED bơm sáng, “Đang phun”, mức phun 2 (R1, R9)"),
    ("4. Mưa", "1:45–2:15", "SV1", "Biến trở mưa thấp + gạt công tắc", "Bơm tắt, Telegram “CÓ MƯA – ĐÃ DỪNG PHUN” (R2)"),
    ("5. Điều khiển từ xa", "2:15–3:00", "SV3", "Tắt mưa; Dashboard “Bật phun”; Telegram /capnuoc_mo, /capnuoc_dong", "Relay đổi, thông báo “ESP32 đã thực hiện” kèm độ trễ"),
    ("6. Bồn cạn", "3:00–3:30", "SV1", "Để AUTO đang phun (36 °C), kéo HC-SR04 lên 95 cm", "R4 tắt bơm, R3 mở van cấp, cảnh báo TANK_DRY; bồn ≥ 20 % thì phun lại"),
    ("7. Mất mạng và đối chiếu", "3:30–4:30", "SV1 + SV2", "Serial net0, bấm lệnh, bật mưa, rồi net1", "OFFLINE, lệnh bị chặn; có mạng lại → cảnh báo mưa hiện kèm “đối chiếu trạng thái ESP32”"),
    ("8. Kết", "4:30–5:00", "SV3", "Telegram /baocao, /ketnoi; mở /phunsuong/log", "Báo cáo ngày, sức khỏe đầu-cuối, nhật ký đủ chuỗi sự kiện"),
]
dv = DataValidation(type="list", formula1='"Đạt,Không đạt,Chưa quay"', allow_blank=True); ws.add_data_validation(dv)
for i, sc in enumerate(SC, 5):
    rowcells(ws, i, list(sc) + [None], bold_first=True)
    ws.cell(row=i, column=6).fill = YELLOW; dv.add(ws.cell(row=i, column=6))
ws.cell(row=5, column=6, value="Chưa quay")

wb.save(OUT)
print("đã lưu", OUT)
