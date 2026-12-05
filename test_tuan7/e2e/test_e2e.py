#!/usr/bin/env python3
"""Kiểm thử E2E Tuần 7: firmware V5 thật ↔ broker ↔ Node-RED thật (flow Tuần 7) ↔ Telegram giả / Dashboard (Chrome).
Dùng: python3 test_e2e.py <flow.json> <fw> <thư mục evidence>"""
import json, os, sys, time, traceback
from concurrent.futures import ThreadPoolExecutor

os.environ["TZ"] = "Asia/Ho_Chi_Minh"; time.tzset()
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from e2elib import Stack, ALLOWED, STRANGER  # noqa: E402

FLOW, FW, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
E2E = os.path.join(OUT, "e2e"); os.makedirs(E2E, exist_ok=True)
SHOTS = os.path.join(OUT, "screenshots"); os.makedirs(SHOTS, exist_ok=True)
ONLY = sys.argv[4].split(",") if len(sys.argv) > 4 else None


def ts():
    return time.strftime("%Y-%m-%d %H:%M:%S")


class R:
    def __init__(self, scen):
        self.scen, self.rows = scen, []

    def add(self, cid, group, steps, expect, ok, actual):
        self.rows.append({"id": cid, "group": group, "steps": steps, "expect": expect, "ok": bool(ok),
                          "actual": actual, "scenario": self.scen})
        print(f"{'ĐẠT ' if ok else 'LỖI '} {cid:8s} {actual}", flush=True)


def short(t, n=160):
    t = t.replace("\n", " ⏎ ").replace("<b>", "").replace("</b>", "").replace("<i>", "").replace("</i>", "")
    return t if len(t) <= n else t[:n] + "…"


def boot(s, steps=()):
    s.start_device(FW, steps)
    s.wait(lambda: s.ctx("online") is True and s.ctx("state") and s.ctx("telemetry"), 25)
    time.sleep(7)   # thêm 1–2 mẫu telemetry nền (như khi chạy Wokwi một lúc rồi mới thao tác)


# ------------------------------------------------------------------ S1: E2 van cấp kẹt mở
def s_e2():
    r = R("S1"); s = Stack("S1_E2_van_cap_ket", FLOW, FW, E2E)
    try:
        boot(s)
        t0 = time.time(); m0 = ts()
        s.dev.send("@d 36")   # 75 % -> 80 %, bơm và van cấp đều tắt
        a = s.wait(lambda: s.logs("VALVE_STUCK", "ALERT", m0), 25)
        tg = s.wait(lambda: s.tg.msgs(t0, ALLOWED, "NGHI VAN CẤP KẸT MỞ"), 10)
        r.add("E2a", "E2 Van cấp kẹt mở", "Bơm + van cấp tắt, kéo HC-SR04 40 → 36 cm (75 → 80 %)",
              "Node-RED báo VALVE_STUCK (critical) trong ≤ 15 s; Telegram nhận tin 🚨 NGHI VAN CẤP KẸT MỞ",
              a and tg and a[0]["level"] == "critical",
              (f"{a[0]['time'][11:]} {a[0]['msg']} | Telegram: {short(tg[0]['text'])}") if a and tg else f"log={a} tg={tg}")
        t1 = time.time(); m1 = ts()
        c = s.wait(lambda: s.logs("VALVE_STUCK", "ALERT_CLEAR", m1), 90)
        tgc = s.wait(lambda: s.tg.msgs(t1, ALLOWED, "Hết cảnh báo van cấp kẹt mở"), 10)
        r.add("E2b", "E2 Van cấp kẹt mở", "Giữ nguyên 36 cm khoảng 1 phút",
              "ALERT_CLEAR VALVE_STUCK; Telegram ✅ Hết cảnh báo van cấp kẹt mở",
              c and tgc, f"sau {time.time()-t1:.0f}s: {c[0]['msg']} | {short(tgc[0]['text'])}" if c and tgc else f"{c} {tgc}")
        m2 = ts()
        s.dev.send("@d 80"); s.dev.send("@fillrate 0.5")   # bồn 25 % -> R3 mở van, nước lên bình thường
        off = s.wait(lambda: [e for e in s.logs("FILL_OFF", None, m2) if "Bồn đầy" in e["msg"]], 150)
        time.sleep(5)
        bad = s.logs("VALVE_STUCK", "ALERT", m2) + s.logs("LEAK", "ALERT", m2)
        r.add("E2c", "E2 Van cấp kẹt mở", "HC-SR04 80 cm (25 %), nước vào đều khi van cấp MỞ cho đến khi đầy",
              "Không báo nhầm VALVE_STUCK (van đang mở thì mực tăng là bình thường); R3 đóng van ở 90 %",
              off and not bad, f"{off[0]['msg']}; không có VALVE_STUCK/LEAK" if off and not bad else f"off={off} bad={bad}")
    except Exception:
        r.add("S1", "lỗi", "", "", False, traceback.format_exc()[-300:])
    finally:
        s.close()
    return r.rows


# ------------------------------------------------------------------ S2: R13 nhắc lại + /xacnhan
def s_r13():
    r = R("S2"); s = Stack("S2_R13_nhac_lai_xac_nhan", FLOW, FW, E2E)
    try:
        boot(s)
        t0 = time.time()
        s.dev.send("@d 95")   # bồn 6 % -> TANK_DRY (critical) từ ESP32
        tg = s.wait(lambda: s.tg.msgs(t0, ALLOWED, "BỒN CẠN"), 20)
        r.add("R13a", "R13 Nhắc cảnh báo", "Kéo HC-SR04 95 cm (bồn 6 %) → TANK_DRY từ ESP32",
              "Telegram nhận tin BỒN CẠN, cuối tin có hướng dẫn “Gõ /xacnhan…”",
              tg and "/xacnhan" in tg[0]["text"], short(tg[0]["text"], 220) if tg else "không có tin")
        rem1 = s.wait(lambda: s.tg.msgs(t0, ALLOWED, "NHẮC LẠI (1/3)"), 150)
        lg1 = s.logs("ALERT_REMIND")
        r.add("R13b", "R13 Nhắc cảnh báo", "Không ai xác nhận, chờ ~2 phút",
              "Sau 120 s bot gửi 🔁 NHẮC LẠI (1/3); nhật ký RULE ALERT_REMIND",
              rem1 and lg1 and 115 <= rem1[0]["t"] - tg[0]["t"] <= 135,
              f"sau {rem1[0]['t']-tg[0]['t']:.0f}s: {short(rem1[0]['text'])} | log: {lg1[0]['msg']}" if rem1 and lg1 else "không nhắc")
        rem2 = s.wait(lambda: s.tg.msgs(t0, ALLOWED, "NHẮC LẠI (2/3)"), 140)
        t2 = time.time()
        s.tg.say("/xacnhan", ALLOWED, "thanh_vien_A")
        rep = s.wait(lambda: s.tg.msgs(t2, ALLOWED, "Đã ghi nhận"), 10)
        ack = s.wait(lambda: s.logs("ALERT_ACK"), 5)
        r.add("R13c", "R13 Nhắc cảnh báo", "Sau lần nhắc 2, thành viên gõ /xacnhan",
              "Bot trả 👍 Đã ghi nhận @thanh_vien_A xác nhận…; nhật ký ALERT_ACK",
              rem2 and rep and ack, f"{short(rep[0]['text'])} | log: {ack[0]['msg']}" if rep and ack else f"rem2={bool(rem2)} rep={rep} ack={ack}")
        time.sleep(140)
        rem3 = s.tg.msgs(t0, ALLOWED, "NHẮC LẠI (3/3)")
        t3 = time.time()
        s.tg.say("/canhbao", ALLOWED)
        cb = s.wait(lambda: s.tg.msgs(t3, ALLOWED, "Cảnh báo đang có"), 10)
        r.add("R13d", "R13 Nhắc cảnh báo", "Chờ thêm 140 s sau khi xác nhận, gõ /canhbao",
              "KHÔNG còn tin nhắc lại; /canhbao ghi “đã xác nhận: @thanh_vien_A”",
              not rem3 and cb and "đã xác nhận" in cb[0]["text"],
              f"không có lần 3; {short(cb[0]['text'])}" if cb and not rem3 else f"rem3={rem3} cb={cb}")
        t4 = time.time()
        s.dev.send("@d 40")
        clr = s.wait(lambda: s.tg.msgs(t4, ALLOWED, "Hết cảnh báo bồn cạn"), 20)
        r.add("R13e", "R13 Nhắc cảnh báo", "Kéo HC-SR04 về 40 cm (bồn có nước lại)",
              "Đã xác nhận nhưng hết lỗi vẫn báo ✅ Hết cảnh báo bồn cạn",
              clr, short(clr[0]["text"]) if clr else "không có")
    except Exception:
        r.add("S2", "lỗi", "", "", False, traceback.format_exc()[-300:])
    finally:
        s.close()
    return r.rows


# ------------------------------------------------------------------ S3: R13 tối đa 3 lần (không ai xác nhận)
def s_r13max():
    r = R("S3"); s = Stack("S3_R13_toi_da_3_lan", FLOW, FW, E2E)
    try:
        boot(s)
        t0 = time.time()
        s.dev.send("@d 95")
        s.wait(lambda: s.tg.msgs(t0, ALLOWED, "BỒN CẠN"), 20)
        time.sleep(490)
        rems = [m for m in s.tg.msgs(t0, ALLOWED, "NHẮC LẠI") if "BỒN CẠN" in m["text"]]
        other = [m for m in s.tg.msgs(t0, ALLOWED, "NHẮC LẠI") if "BỒN CẠN" not in m["text"]]
        r.add("R13f", "R13 Nhắc cảnh báo", "TANK_DRY, không ai xác nhận trong 8 phút",
              "Nhắc TANK_DRY đúng 3 lần (120/240/360 s), lần 3 ghi “Đây là lần nhắc cuối”, sau đó dừng "
              "(mỗi cảnh báo critical đếm riêng – FILL_LOCK xuất hiện sau cũng có lượt nhắc riêng)",
              len(rems) == 3 and "lần nhắc cuối" in rems[-1]["text"],
              (f"FILL_LOCK nhắc riêng {len(other)} lần; " if other else "") +
              f"{len(rems)} lần nhắc, lúc " + ", ".join(f"{m['t']-t0:.0f}s" for m in rems) +
              (f"; lần cuối: …{short(rems[-1]['text'][-60:])}" if rems else ""))
    except Exception:
        r.add("S3", "lỗi", "", "", False, traceback.format_exc()[-300:])
    finally:
        s.close()
    return r.rows


# ------------------------------------------------------------------ S4: R12 báo cáo + R6 hold
def s_r12():
    hour = time.localtime().tm_hour
    r = R("S4"); s = Stack("S4_R12_bao_cao_R6_hold", FLOW, FW, E2E,
                           cfg_patch=[("reportHour: 18,", f"reportHour: {hour},")])
    try:
        boot(s)
        t0 = time.time(); m0 = ts()
        s.dev.send("@t 36"); s.dev.send("@h 40")
        lim = s.wait(lambda: s.logs("DAILY_LIMIT", "ALERT", m0), 120)
        hold = s.wait(lambda: (s.ctx("state") or {}).get("hold") is True, 15)
        r.add("R11-N1", "R11 qua Node-RED", "36 °C / 40 % phun đến khi chạm hạn mức R6 (60 s)",
              "R6 gửi spray=off kèm hold:true → ESP32 MANUAL + hold=true",
              lim and hold, f"{lim[0]['msg']} | state.hold={hold}" if lim else "không chạm hạn mức")
        s.dev.send("@ao 800"); s.dev.send("@do 0"); time.sleep(10); s.dev.send("@ao 3500"); s.dev.send("@do 1")
        tm = time.time()
        time.sleep(125)
        st = s.ctx("state") or {}
        back = s.logs("MANUAL_TIMEOUT", None, m0)
        r.add("R11-N2", "R11 qua Node-RED", "Chờ thêm > 120 s sau khi R6 khóa phun",
              "ESP32 vẫn MANUAL (không tự về AUTO), không phun lại",
              st.get("mode") == "MANUAL" and not back and not st.get("pump"),
              f"mode={st.get('mode')}, hold={st.get('hold')}, pump={st.get('pump')}, MANUAL_TIMEOUT={len(back)}")
        sched = [e for e in s.logs("DAILY_REPORT") if "(" not in e["msg"].split("chat")[-1]]
        sent_sched = s.tg.msgs(t0 - 60, ALLOWED, "BÁO CÁO NGÀY")
        r.add("R12c", "R12 Báo cáo ngày", f"Đặt reportHour = giờ hiện tại ({hour}h), chạy ~4 phút",
              "Node “Mỗi phút” gửi báo cáo tự động đúng 1 lần/ngày (không gửi lặp mỗi phút)",
              len(sched) == 1, f"{len(sched)} báo cáo tự động: {sched[0]['msg'] if sched else ''}")
        t1 = time.time()
        s.tg.say("/baocao", ALLOWED)
        rep = s.wait(lambda: s.tg.msgs(t1, ALLOWED, "BÁO CÁO NGÀY"), 10)
        txt = rep[0]["text"] if rep else ""
        ok = rep and "Số đợt phun: <b>" in txt and "Hết hạn mức phun ×1" in txt and "Có mưa ×1" in txt and "đã chạm hạn mức" in txt
        r.add("R12a", "R12 Báo cáo ngày", "Sau khi phun + chạm hạn mức + 1 lần mưa, gõ /baocao",
              "Bot trả báo cáo: thời gian phun / hạn mức, số đợt, nhiệt cao-thấp, bồn thấp nhất, cảnh báo trong ngày",
              ok, short(txt, 400))
        t2 = time.time()
        s.inject("ps26000000000073")
        demo = s.wait(lambda: s.tg.msgs(t2, ALLOWED, "BÁO CÁO NGÀY"), 10)
        lg = s.wait(lambda: [e for e in s.logs("DAILY_REPORT") if "nút demo" in e["msg"]], 5)
        r.add("R12b", "R12 Báo cáo ngày", "Bấm inject “Demo: gửi báo cáo ngay”",
              "Gửi tới mọi chat ID được phép; nhật ký RULE DAILY_REPORT", demo and lg,
              lg[0]["msg"] if lg else "không có")
    except Exception:
        r.add("S4", "lỗi", "", "", False, traceback.format_exc()[-300:])
    finally:
        s.close()
    return r.rows


# ------------------------------------------------------------------ S5: R5 ban đêm + hold + lệnh Telegram ban đêm
def s_r5():
    # hạn mức R6 nâng lên 600 s để lần bơm tay 60 s trong kịch bản không chạm R6
    r = R("S5"); s = Stack("S5_R5_dem_hold", FLOW, FW, E2E, cfg_patch=[("dailySprayLimitS: 60,", "dailySprayLimitS: 600,")])
    try:
        boot(s)
        m0 = ts()
        s.inject("ps26000000000014")   # Demo: ngoài giờ
        ack = s.wait(lambda: [e for e in s.logs(None, "ACK", m0) if "spray=off" in e["code"]], 10)
        st = s.wait(lambda: (s.ctx("state") or {}).get("hold") is True and s.ctx("state"), 10) or {}
        r.add("R11-N3", "R11 qua Node-RED", "Bấm “Demo: ngoài giờ” (R5)",
              "Lệnh spray=off kèm hold → ESP32 trả “(giữ MANUAL)”, state.hold = true",
              ack and "giữ MANUAL" in ack[0]["msg"] and st.get("hold"),
              f"{ack[0]['msg']} | mode={st.get('mode')} hold={st.get('hold')}" if ack else "không ack")
        t1 = time.time(); m1 = ts()
        s.tg.say("/phun_bat", ALLOWED)
        okm = s.wait(lambda: s.tg.msgs(t1, ALLOWED, "ESP32 đã thực hiện"), 10)
        cmd = [e for e in s.logs(None, "CMD", m1) if e["code"] == "spray=on"]
        r.add("R11-N4", "R11 qua Node-RED", "Ngoài giờ, gõ /phun_bat trên Telegram",
              "Node-RED tự thêm hold (log “(giữ MANUAL)”), ESP32 bật bơm, báo tự tắt sau 60 s",
              okm and cmd and "giữ MANUAL" in cmd[0]["msg"] and "tự tắt sau 60s" in okm[0]["text"],
              f"log: {cmd[0]['msg']} | bot: {short(okm[0]['text'])}" if okm and cmd else f"{cmd} {okm}")
        to = s.wait(lambda: s.logs("MANUAL_SPRAY_TIMEOUT", None, m1), 75)
        r.add("R11-N5", "R11 qua Node-RED", "Để bơm chạy, không gửi lệnh tắt",
              "Sau 60 s ESP32 tự tắt bơm, nhật ký Node-RED có MANUAL_SPRAY_TIMEOUT (nguồn ESP32)",
              to, f"{to[0]['time'][11:]} {to[0]['msg']}" if to else "không tự tắt")
        time.sleep(70)
        st = s.ctx("state") or {}
        back = s.logs("MANUAL_TIMEOUT", None, m0)
        r.add("R11-N6", "R11 qua Node-RED", "Chờ > 120 s sau lệnh /phun_bat (vẫn ngoài giờ)",
              "Vẫn MANUAL (giữ), không tự về AUTO ban đêm", st.get("mode") == "MANUAL" and not back,
              f"mode={st.get('mode')}, hold={st.get('hold')}, MANUAL_TIMEOUT={len(back)}")
        m2 = ts()
        s.inject("ps26000000000013")   # Demo: vào giờ
        auto = s.wait(lambda: (s.ctx("state") or {}).get("mode") == "AUTO", 10)
        st = s.ctx("state") or {}
        r.add("R11-N7", "R11 qua Node-RED", "Bấm “Demo: vào giờ hoạt động”",
              "mode=auto → ESP32 về AUTO, hold = false", auto and st.get("hold") is False,
              f"mode={st.get('mode')}, hold={st.get('hold')}")
    except Exception:
        r.add("S5", "lỗi", "", "", False, traceback.format_exc()[-300:])
    finally:
        s.close()
    return r.rows


# ------------------------------------------------------------------ S6: E1 + Dashboard (Chrome)
def s_e1_dash():
    from playwright.sync_api import sync_playwright
    # hạn mức R6 600 s: kịch bản này phun liên tục ~6 phút, không muốn R6 chen vào ảnh chụp Dashboard
    r = R("S6"); s = Stack("S6_E1_dashboard", FLOW, FW, E2E, cfg_patch=[("dailySprayLimitS: 60,", "dailySprayLimitS: 600,")])
    pw = br = None
    try:
        boot(s)
        pw = sync_playwright().start()
        br = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
        pg = br.new_page(viewport={"width": 1440, "height": 1100}, device_scale_factor=1)
        errors = []
        pg.on("pageerror", lambda e: errors.append(str(e)))
        pg.goto(f"http://127.0.0.1:{s.nr}/dashboard/phunsuong")
        pg.wait_for_selector("text=Luật nghiệp vụ", timeout=30000)
        s.dev.send("@t 39"); s.dev.send("@h 40")
        pg.wait_for_selector("text=Mức phun 3", timeout=30000)
        time.sleep(2)
        pg.screenshot(path=os.path.join(SHOTS, "w7_dashboard_phun_muc3.png"), full_page=True)
        r.add("D-W7a", "Dashboard Tuần 7", "39 °C / 40 % – mở /dashboard/phunsuong",
              "Thẻ trạng thái hiện chip “Mức phun 3 · 40 s / nghỉ 10 s”, thẻ R9 tô sáng M3; không lỗi JavaScript",
              pg.locator(".w7 .lv.cur").count() == 1 and not errors,
              f"chip: {pg.locator('.chip-lv').inner_text()} | ô sáng: {pg.locator('.w7 .lv.cur').inner_text().replace(chr(10), ' ')} | lỗi JS: {len(errors)}")
        pg.click(".seg button:has-text('Điều khiển tay')")
        pg.wait_for_selector(".chip-man", timeout=15000)
        time.sleep(2)
        man = pg.locator(".chip-man").inner_text()
        r.add("D-W7b", "Dashboard Tuần 7", "Bấm “Điều khiển tay”",
              "Chip đếm lùi “Tự về AUTO sau …” (R11)", "Tự về AUTO sau" in man, man)
        pg.click(".seg button:has-text('Tự động')")
        t0 = time.time(); m0 = ts()
        s.dev.send("@d 80")   # 25 %: R3 mở van, không lên nước
        s.wait(lambda: s.logs("FILL_LOCK", "ALERT", m0), 300, every=2)
        pg.wait_for_selector("text=Đã khóa châm bồn", timeout=20000)
        time.sleep(2)
        pg.screenshot(path=os.path.join(SHOTS, "w7_dashboard_E1_khoa_cham_bon.png"), full_page=True)
        nf = s.tg.msgs(t0, ALLOWED, "KHÔNG LÊN NƯỚC")
        lk = s.tg.msgs(t0, ALLOWED, "ĐÃ KHÓA CHÂM BỒN")
        r.add("E1-N1", "E1 qua Node-RED", "HC-SR04 80 cm (25 %), không kéo lại – chờ ~4,5 phút",
              "Telegram: 🚱 tin FILL_NO_FLOW rồi ⛔ ĐÃ KHÓA CHÂM BỒN; Dashboard hiện “Đã khóa châm bồn” + nút “Mở khóa châm bồn”",
              nf and lk and pg.locator("text=Mở khóa châm bồn").count() >= 1,
              (f"FILL_NO_FLOW sau {nf[0]['t']-t0:.0f}s, FILL_LOCK sau {lk[0]['t']-t0:.0f}s | {short(lk[0]['text'])}") if nf and lk else f"nf={nf} lk={lk}")
        # cảnh báo critical -> dải đỏ + nút xác nhận
        pg.wait_for_selector(".ack-btn", timeout=10000)
        m1 = ts()
        pg.click(".ack-btn")
        ack = s.wait(lambda: s.logs("ALERT_ACK", None, m1), 10)
        pg.wait_for_selector("text=Dashboard đã xác nhận", timeout=10000)
        r.add("D-W7c", "Dashboard Tuần 7", "Bấm “Đã biết – dừng nhắc lại” trên dải cảnh báo",
              "Nhật ký ALERT_ACK (nguồn dashboard); chip ghi “✓ Dashboard đã xác nhận”; R13 không nhắc nữa",
              ack and ack[0]["source"] == "dashboard", ack[0]["msg"] if ack else "không có")
        pg.screenshot(path=os.path.join(SHOTS, "w7_dashboard_da_xac_nhan.png"), full_page=True)
        m2 = ts(); t2 = time.time()
        pg.click("button:has-text('Mở khóa châm bồn')")
        a2 = s.wait(lambda: [e for e in s.logs(None, "ACK", m2) if "fillreset" in e["code"]], 10)
        clr = s.wait(lambda: s.tg.msgs(t2, ALLOWED, "Hết cảnh báo khóa châm bồn"), 15)
        fon = s.wait(lambda: s.logs("FILL_ON", None, m2), 10)
        r.add("E1-N2", "E1 qua Node-RED", "Bấm “Mở khóa châm bồn” trên Dashboard",
              "ESP32 nhận fillreset → mở khóa; Telegram ✅ Hết cảnh báo khóa châm bồn; AUTO mở lại van cấp (R3)",
              a2 and clr and fon, f"{a2[0]['msg']} | {fon[0]['msg']} | {short(clr[0]['text'])}" if a2 and clr and fon else f"{a2} {clr} {fon}")
        pg.set_viewport_size({"width": 400, "height": 860})
        time.sleep(2)
        pg.screenshot(path=os.path.join(SHOTS, "w7_dashboard_dien_thoai.png"), full_page=True)
        r.add("D-W7d", "Dashboard Tuần 7", "Thu cửa sổ còn 400 px (điện thoại)",
              "Bố cục 1 cột, không lỗi JavaScript trong suốt phiên", not errors, f"lỗi JS: {errors[:2] if errors else 0}")
    except Exception:
        r.add("S6", "lỗi", "", "", False, traceback.format_exc()[-400:])
    finally:
        if br: br.close()
        if pw: pw.stop()
        s.close()
    return r.rows


# ------------------------------------------------------------------ S7: E3 + R9/R10 + Telegram mở khóa + hồi quy tuần 6
def s_e3_r9():
    r = R("S7"); s = Stack("S7_E3_R9_Telegram", FLOW, FW, E2E)
    try:
        boot(s)
        t0 = time.time()
        s.tg.say("/help", ALLOWED)
        h = s.wait(lambda: s.tg.msgs(t0, ALLOWED, "/xacnhan"), 10)
        r.add("T-W7a", "Telegram Tuần 7", "Gõ /help", "Danh sách có thêm /xacnhan, /mokhoacap, /baocao",
              h and "/mokhoacap" in h[0]["text"] and "/baocao" in h[0]["text"], short(h[0]["text"][-170:]) if h else "")
        s.tg.say("/baocao", STRANGER, "nguoi_la")
        den = s.wait(lambda: s.tg.msgs(t0, STRANGER, "chưa được phép"), 10)
        r.add("T-W7b", "Telegram Tuần 7", "Tài khoản lạ gõ /baocao", "Bị từ chối, ghi SECURITY TG_DENIED",
              den and s.logs("TG_DENIED"), short(den[0]["text"]) if den else "")
        t1 = time.time(); m1 = ts()
        s.dev.send("@do 0")   # gạt công tắc DO ướt, AO vẫn khô
        rs = s.wait(lambda: s.tg.msgs(t1, ALLOWED, "CẢM BIẾN MƯA BÁO LỆCH"), 50)
        rain = s.tg.msgs(t1, ALLOWED, "CÓ MƯA")
        r.add("E3-N1", "E3 qua Node-RED", "Chỉ gạt công tắc mưa (DO ướt), biến trở để khô (AO 3500)",
              "Telegram: 🌧 CÓ MƯA, ~30 s sau 🛠 CẢM BIẾN MƯA BÁO LỆCH",
              rs and rain and 25 <= rs[0]["t"] - rain[0]["t"] <= 40,
              f"sau {rs[0]['t']-rain[0]['t']:.0f}s: {short(rs[0]['text'])}" if rs and rain else f"rs={rs} rain={rain}")
        t2 = time.time()
        s.dev.send("@do 1")
        cl = s.wait(lambda: s.tg.msgs(t2, ALLOWED, "Hết cảnh báo cảm biến mưa lệch"), 15)
        r.add("E3-N2", "E3 qua Node-RED", "Gạt công tắc về khô", "✅ Hết cảnh báo cảm biến mưa lệch",
              cl, short(cl[0]["text"]) if cl else "")
        time.sleep(32)   # hết khóa sau mưa
        m3 = ts()
        s.dev.send("@d 78")   # 27,5 % -> R10
        s.dev.send("@fillrate 0")
        s.dev.send("@t 39"); s.dev.send("@h 40")
        sp = s.wait(lambda: [e for e in s.logs("STATE_CHANGE", None, m3) if "-> SPRAYING" in e["msg"]], 20)
        t3 = time.time()
        s.tg.say("/trangthai", ALLOWED)
        tt = s.wait(lambda: s.tg.msgs(t3, ALLOWED, "Trạng thái dàn phun"), 10)
        r.add("R10-N", "R10 qua Node-RED", "Bồn 27,5 %, 39 °C / 40 %, gõ /trangthai khi đang phun",
              "Nhật ký: R9 mức 1 + “R10 bồn < 30%”; /trangthai ghi “Mức phun: 1 … R10 hạ mức do bồn thấp”",
              sp and "R10" in sp[0]["msg"] and tt and "R10 hạ mức" in tt[0]["text"],
              f"{sp[0]['msg']} | {short(tt[0]['text'][-120:])}" if sp and tt else f"{sp} {tt}")
        s.dev.send("@d 40")
        time.sleep(3)   # chờ ESP32 đọc mức mới (chu kỳ đọc cảm biến 2 s)
        m4 = ts()
        nxt = s.wait(lambda: [e for e in s.logs("STATE_CHANGE", None, m4) if "-> SPRAYING" in e["msg"]], 70)
        r.add("R9-N", "R9 qua Node-RED", "Kéo bồn về 75 %, chờ đợt phun kế tiếp",
              "Đợt mới phun mức 3 (40 s / 10 s), Node-RED nhận đúng mức qua state.sprayLv",
              nxt and "mức 3" in nxt[0]["msg"], f"{nxt[0]['msg']} | sprayLv={(s.ctx('state') or {}).get('sprayLv')}" if nxt else "")
    except Exception:
        r.add("S7", "lỗi", "", "", False, traceback.format_exc()[-300:])
    finally:
        s.close()
    return r.rows


# ------------------------------------------------------------------ S8: E1 + /mokhoacap trên Telegram
def s_e1_tg():
    r = R("S8"); s = Stack("S8_E1_Telegram", FLOW, FW, E2E)
    try:
        boot(s)
        t0 = time.time()
        s.dev.send("@d 80")
        lk = s.wait(lambda: s.tg.msgs(t0, ALLOWED, "ĐÃ KHÓA CHÂM BỒN"), 300, every=2)
        t1 = time.time()
        s.tg.say("/trangthai", ALLOWED)
        tt = s.wait(lambda: s.tg.msgs(t1, ALLOWED, "Trạng thái dàn phun"), 10)
        r.add("E1-N3", "E1 qua Node-RED", "Sau khi FILL_LOCK, gõ /trangthai",
              "Có dòng “⛔ Đã KHÓA châm bồn – kiểm tra nguồn nước rồi gõ /mokhoacap”",
              lk and tt and "KHÓA châm bồn" in tt[0]["text"], short(tt[0]["text"][-110:]) if tt else "")
        t2 = time.time()
        s.tg.say("/mokhoacap", ALLOWED)
        ok = s.wait(lambda: s.tg.msgs(t2, ALLOWED, "ESP32 đã thực hiện"), 10)
        clr = s.wait(lambda: s.tg.msgs(t2, ALLOWED, "Hết cảnh báo khóa châm bồn"), 15)
        r.add("E1-N4", "E1 qua Node-RED", "Gõ /mokhoacap",
              "✅ ESP32 đã thực hiện: [E1] Đã mở khóa châm bồn (kèm độ trễ); ✅ Hết cảnh báo khóa châm bồn",
              ok and "[E1]" in ok[0]["text"] and clr, f"{short(ok[0]['text'])} | {short(clr[0]['text'])}" if ok and clr else f"{ok} {clr}")
    except Exception:
        r.add("S8", "lỗi", "", "", False, traceback.format_exc()[-300:])
    finally:
        s.close()
    return r.rows


SCEN = {"S1": s_e2, "S2": s_r13, "S3": s_r13max, "S4": s_r12, "S5": s_r5, "S6": s_e1_dash, "S7": s_e3_r9, "S8": s_e1_tg}
todo = [k for k in SCEN if not ONLY or k in ONLY]
rows = []
with ThreadPoolExecutor(max_workers=4) as ex:
    for res in ex.map(lambda k: SCEN[k](), todo):
        rows += res
order = {k: i for i, k in enumerate(SCEN)}
rows.sort(key=lambda x: order.get(x["scenario"], 99))
prev = []
pf = os.path.join(OUT, "results_e2e.json")
if ONLY and os.path.exists(pf):
    prev = [x for x in json.load(open(pf, encoding="utf-8")) if x["scenario"] not in todo]
allrows = sorted(prev + rows, key=lambda x: order.get(x["scenario"], 99))
json.dump(allrows, open(pf, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print(f"\nTổng: {sum(x['ok'] for x in allrows)}/{len(allrows)} ĐẠT")
