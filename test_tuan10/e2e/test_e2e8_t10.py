#!/usr/bin/env python3
"""Kiểm thử tích hợp đầu-cuối Tuần 8: firmware V5.1 ↔ mạng giả lập ↔ broker ↔ Node-RED (flow tuần 8) ↔ Telegram giả / Dashboard (Chrome).
Dùng: python3 test_e2e8.py <flow.json> <fw> <thư mục evidence> [S1,S2,...]"""
import json, os, statistics, sys, time, traceback, random
from concurrent.futures import ThreadPoolExecutor

os.environ["TZ"] = "Asia/Ho_Chi_Minh"; time.tzset()
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from e2elib import Stack, ALLOWED, STRANGER  # noqa: E402

FLOW, FW, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
ONLY = sys.argv[4].split(",") if len(sys.argv) > 4 else None
E2E = os.path.join(OUT, "e2e"); os.makedirs(E2E, exist_ok=True)
SHOTS = os.path.join(OUT, "screenshots"); os.makedirs(SHOTS, exist_ok=True)
# Lịch R5 mở cả ngày để kết quả không phụ thuộc giờ chạy test; “ban đêm” dùng nút demo
DAY = [("scheduleStartHour: 8,", "scheduleStartHour: 0,"), ("scheduleEndHour: 18,", "scheduleEndHour: 24,")]
INTERNET = dict(delay=120, jitter=60)   # giả lập Wokwi ↔ broker công cộng: ~120 ± 60 ms mỗi chiều
METRICS = {}


def ts():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def ms(a, b):
    return None if a is None or b is None else round((b - a) * 1000)


def stat(xs):
    xs = sorted(x for x in xs if x is not None)
    if not xs:
        return {}
    return {"n": len(xs), "min": xs[0], "p50": xs[len(xs) // 2], "p95": xs[min(len(xs) - 1, int(0.95 * len(xs)))],
            "max": xs[-1], "avg": round(statistics.mean(xs))}


def fs(d):
    return f"n={d.get('n')}, trung vị {d.get('p50')} ms, p95 {d.get('p95')} ms, max {d.get('max')} ms" if d else "không có số đo"


class R:
    def __init__(self, scen):
        self.scen, self.rows = scen, []

    def add(self, cid, group, steps, expect, ok, actual):
        self.rows.append({"id": cid, "group": group, "steps": steps, "expect": expect, "ok": bool(ok),
                          "actual": actual, "scenario": self.scen})
        print(f"{'ĐẠT ' if ok else 'LỖI '} {cid:7s} {actual}", flush=True)


def short(t, n=170):
    t = t.replace("\n", " ⏎ ").replace("<b>", "").replace("</b>", "").replace("<i>", "").replace("</i>", "")
    return t if len(t) <= n else t[:n] + "…"


def boot(s, net=INTERNET, steps=()):
    s.start_device(FW, steps, net)
    s.wait(lambda: s.ctx("online") is True and s.ctx("state") and s.ctx("telemetry"), 30)
    time.sleep(7)


def pub_time(s, pred, since):
    """thời điểm firmware phát bản tin thỏa pred (trước khi qua mạng giả lập)"""
    for t, topic, payload in list(s.dev.pubs):
        if t >= since and pred(topic, payload):
            return t
    return None


def browser():
    from playwright.sync_api import sync_playwright
    pw = sync_playwright().start()
    br = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    return pw, br


# ------------------------------------------------------------------ S1: M4 qua Dashboard – hai chiều + đo độ trễ
def s1():
    r = R("S1"); s = Stack("S1_M4_Dashboard_hai_chieu", FLOW, FW, E2E, cfg_patch=DAY)
    pw = br = None
    try:
        boot(s)
        pw, br = browser()
        pg = br.new_page(viewport={"width": 1440, "height": 1100})
        errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)))
        pg.goto(f"http://127.0.0.1:{s.nr}/dashboard/phunsuong")
        pg.wait_for_selector("text=Kết nối đầu-cuối", timeout=30000)
        # --- Uplink: cảm biến -> ESP32 -> MQTT -> Node-RED -> Dashboard
        t0 = time.time()
        s.dev.send("@t 36"); s.dev.send("@h 40")
        pg.wait_for_selector(".chip:has-text('Mức phun')", timeout=30000)
        t_dash = time.time()
        t_pub = pub_time(s, lambda tp, p: tp.endswith("/event") and "-> SPRAYING" in p, t0)
        t_relay = s.dev.pin_after(t0, 26, 1, 1)
        up = ms(t_pub, t_dash)
        r.add("U1", "Uplink", "Kéo DHT22 36 °C / 40 % (AUTO), Dashboard đang mở",
              "ESP32 tự bật bơm (R1); Dashboard chuyển “Đang phun” + chip mức phun; đo thời gian ESP32 phát → Dashboard hiện",
              t_pub and t_relay and up is not None and up < 3000,
              f"Kéo cảm biến → ESP32 quyết định phun: {ms(t0, t_pub)} ms (gồm chu kỳ đọc + lọc DHT); "
              f"ESP32 phát → Dashboard hiện: {up} ms")
        METRICS["uplink_dashboard_ms"] = up
        # --- Uplink cảnh báo -> Telegram + Dashboard
        t1 = time.time()
        s.dev.send("@ao 800"); s.dev.send("@do 0")
        tg = s.wait(lambda: s.tg.msgs(t1, ALLOWED, "CÓ MƯA"), 20, every=0.05)
        pg.wait_for_selector(".alert-chip:has-text('Có mưa')", timeout=20000)
        t_chip = time.time()
        t_ev = pub_time(s, lambda tp, p: tp.endswith("/event") and '"RAIN"' in p and '"ALERT"' in p, t1)
        r.add("U2", "Uplink", "Vặn biến trở mưa xuống thấp + gạt công tắc mưa (đang phun)",
              "ESP32 dừng phun (R2), cảnh báo RAIN đi lên tới Telegram và Dashboard; đo thời gian ESP32 phát → nơi nhận",
              tg and t_ev, f"ESP32 phát → Telegram: {ms(t_ev, tg[0]['t'])} ms; → Dashboard: {ms(t_ev, t_chip)} ms | {short(tg[0]['text'], 90)}")
        METRICS["uplink_alert_telegram_ms"] = ms(t_ev, tg[0]["t"]) if tg else None
        s.dev.send("@ao 3500"); s.dev.send("@do 1"); s.dev.send("@t 28"); time.sleep(6)
        # --- Downlink: Dashboard -> Node-RED -> MQTT -> ESP32 -> relay, rồi ack -> toast
        click_relay, click_toast, ok_n = [], [], 0
        seq = [("Bật phun", 26, 1), ("Tắt phun", 26, 0), ("Mở van cấp", 13, 1), ("Đóng van cấp", 13, 0)] * 3
        for label, pin, val in seq:
            pg.wait_for_selector(f".btn:has-text('{label}'):not([disabled])", timeout=10000)
            tc = time.time()
            pg.click(f".btn:has-text('{label}')")
            tr = s.dev.pin_after(tc - 0.05, pin, val, 8)
            try:
                pg.wait_for_selector(".toast.ok", timeout=8000)
                tt = time.time()
            except Exception:
                tt = None
            click_relay.append(ms(tc, tr)); click_toast.append(ms(tc, tt))
            ok_n += bool(tr and tt)
            pg.wait_for_selector(".toast", state="detached", timeout=10000)
        d1, d2 = stat(click_relay), stat(click_toast)
        METRICS["downlink_dashboard_relay"] = d1; METRICS["downlink_dashboard_toast"] = d2
        r.add("D1", "Downlink", "Bấm lần lượt Bật phun / Tắt phun / Mở van cấp / Đóng van cấp, lặp 3 vòng (12 lệnh)",
              "12/12 lệnh làm relay đổi đúng trạng thái và Dashboard hiện “ESP32 đã thực hiện”",
              ok_n == 12, f"{ok_n}/12 đạt. Bấm → relay: {fs(d1)}. Bấm → toast: {fs(d2)}")
        pg.click(".seg button:has-text('Tự động')")
        time.sleep(3)
        pg.screenshot(path=os.path.join(SHOTS, "w8_dashboard_sau_12_lenh.png"), full_page=True)
        e = s.ctx("e2e") or {}
        r.add("D2", "Dashboard", "Xem thẻ “Kết nối đầu-cuối” sau các bước trên",
              "Thẻ báo Ổn định, khứ hồi ping có số liệu, lệnh gửi = thực hiện, 0 quá hạn, không lỗi JavaScript",
              e.get("verdict") == "ok" and e["cmd"]["timeout"] == 0 and e["rtt"]["n"] >= 1 and not errs,
              f"verdict={e.get('verdict')}, lệnh {e['cmd']}, khứ hồi {e['rtt'].get('p50')}/{e['rtt'].get('p95')} ms (p50/p95), lỗi JS {len(errs)}")
    except Exception:
        r.add("S1", "lỗi", "", "", False, traceback.format_exc()[-400:])
    finally:
        if br: br.close()
        if pw: pw.stop()
        s.close()
    return r.rows


# ------------------------------------------------------------------ S2: M4 qua Telegram – hai chiều, 20 lệnh
def s2():
    r = R("S2"); s = Stack("S2_M4_Telegram_hai_chieu", FLOW, FW, E2E, cfg_patch=DAY)
    try:
        boot(s)
        lat_relay, lat_reply, ok_n = [], [], 0
        cmds = [("/phun_bat", 26, 1), ("/phun_tat", 26, 0), ("/capnuoc_mo", 13, 1), ("/capnuoc_dong", 13, 0)] * 5
        for c, pin, val in cmds:
            t0 = time.time()
            s.tg.say(c, ALLOWED)
            tr = s.dev.pin_after(t0, pin, val, 10)
            rep = s.wait(lambda: s.tg.msgs(t0, ALLOWED, "ESP32 đã thực hiện"), 10, every=0.05)
            lat_relay.append(ms(t0, tr)); lat_reply.append(ms(t0, rep[0]["t"]) if rep else None)
            ok_n += bool(tr and rep)
            time.sleep(1)
        a, b = stat(lat_relay), stat(lat_reply)
        METRICS["downlink_telegram_relay"] = a; METRICS["downlink_telegram_reply"] = b
        r.add("T1", "Downlink", "Gửi 20 lệnh Telegram xen kẽ /phun_bat /phun_tat /capnuoc_mo /capnuoc_dong",
              "20/20 lệnh tới relay đúng trạng thái, bot trả “✅ ESP32 đã thực hiện”",
              ok_n == 20, f"{ok_n}/20 đạt. Bot nhận → relay: {fs(a)}. Bot nhận → trả lời ✅: {fs(b)} (chưa tính thời gian Telegram thật)")
        t1 = time.time()
        s.tg.say("/ketnoi", ALLOWED)
        k = s.wait(lambda: s.tg.msgs(t1, ALLOWED, "Kết nối đầu-cuối"), 10)
        r.add("T2", "Telegram", "Gõ /ketnoi", "Bot trả tình trạng ESP32, bản tin mất, khứ hồi ping, thống kê lệnh",
              k and "Khứ hồi" in k[0]["text"] and "gửi 20" in k[0]["text"], short(k[0]["text"], 300) if k else "")
        s.tg.say("/ketnoi", STRANGER, "nguoi_la")
        den = s.wait(lambda: s.tg.msgs(t1, STRANGER, "chưa được phép"), 10)
        r.add("T3", "Telegram", "Tài khoản lạ gõ /ketnoi", "Bị từ chối như mọi lệnh khác", den, short(den[0]["text"]) if den else "")
    except Exception:
        r.add("S2", "lỗi", "", "", False, traceback.format_exc()[-400:])
    finally:
        s.close()
    return r.rows


# ------------------------------------------------------------------ S3: I1 lệnh khi offline + I2 lệnh không phản hồi / phản hồi trễ
def s3():
    r = R("S3"); s = Stack("S3_I1_I2_offline_quahan", FLOW, FW, E2E, cfg_patch=DAY)
    pw = br = None
    try:
        boot(s)
        pw, br = browser()
        pg = br.new_page(viewport={"width": 1440, "height": 1000})
        pg.goto(f"http://127.0.0.1:{s.nr}/dashboard/phunsuong")
        pg.wait_for_selector("text=SMART MISTING SYSTEM", timeout=30000)
        s.dev.send("net0")
        s.wait(lambda: s.ctx("online") is False, 30)
        n_before = len(s.dev.cmds_in)
        t0 = time.time()
        pg.wait_for_selector(".hs.bad:has-text('Offline')", timeout=10000)
        dis = pg.get_by_role("button", name="Bật phun", exact=True).is_disabled()
        t_toast = time.time()
        s.tg.say("/phun_bat", ALLOWED)
        tg = s.wait(lambda: s.tg.msgs(t0, ALLOWED, "offline"), 10)
        bl = s.logs(None, "CMD_BLOCKED")
        pg.screenshot(path=os.path.join(SHOTS, "w8_dashboard_lenh_khi_offline.png"), full_page=False)
        r.add("I1", "Lệnh khi offline", "Gõ net0 trên Serial (ESP32 mất mạng, broker gửi Last Will), rồi bấm “Bật phun” và gõ /phun_bat",
              "Dashboard báo ngay “Không gửi được lệnh – ESP32 đang offline”; bot trả 🔌; nhật ký CMD_BLOCKED; không lệnh nào đi xuống broker",
              tg and dis and len(bl) == 1 and len(s.dev.cmds_in) == n_before,
              f"Dashboard tuần 10: ESP32 Offline, nút điều khiển bị khóa = {dis}; bot: {short(tg[0]['text'], 90)}; CMD_BLOCKED ×{len(bl)}; lệnh tới broker: {len(s.dev.cmds_in) - n_before}" if tg else f"tg={tg} bl={bl}")
        s.dev.send("net1")
        s.wait(lambda: s.ctx("online") is True, 40)
        time.sleep(4)
        # I2a: lệnh bị mất (mạng chặn chiều xuống) -> báo quá hạn
        s.dev.net["drop_cmd"] = True
        t1 = time.time()
        s.tg.say("/phun_bat", ALLOWED)
        to = s.wait(lambda: s.tg.msgs(t1, ALLOWED, "không phản hồi"), 20)
        lg = s.logs(None, "CMD_TIMEOUT")
        # Tuần 10: bấm “Tắt phun” trên Dashboard khi lệnh bị mất -> khung ACK báo “Không có phản hồi”
        t1d = time.time()
        pg.get_by_role("button", name="Tắt phun", exact=True).click()
        pg.wait_for_selector(".ack-now.bad:has-text('Không có phản hồi')", timeout=20000)
        r.add("I2d", "Lệnh không phản hồi (Dashboard tuần 10)", "Mạng chặn chiều xuống, bấm “Tắt phun” trên Dashboard",
              "Khung ACK: đang chờ… rồi sau 10 s báo “Không có phản hồi”", True, f"báo quá hạn trên Dashboard sau {time.time() - t1d:.1f} s")
        pg.screenshot(path=os.path.join(SHOTS, "w10_dashboard_lenh_qua_han.png"), full_page=False)
        r.add("I2a", "Lệnh không phản hồi", "Mạng giả lập chặn chiều xuống (lệnh mất giữa broker và ESP32), gõ /phun_bat",
              "Sau 10 s bot báo “⚠️ ESP32 không phản hồi lệnh spray=on sau 10 s”; nhật ký CMD_TIMEOUT",
              to and lg and 9.5 <= to[0]["t"] - t1 <= 13, f"sau {to[0]['t'] - t1:.1f} s: {short(to[0]['text'], 120)}" if to else f"lg={lg}")
        # I2b: lệnh tới trễ 13 s -> báo quá hạn rồi báo phản hồi trễ
        s.dev.net["drop_cmd"] = False; s.dev.net["cmd_delay"] = 13000
        t2 = time.time()
        s.tg.say("/phun_tat", ALLOWED)
        late = s.wait(lambda: s.tg.msgs(t2, ALLOWED, "Phản hồi trễ"), 25)
        to2 = s.tg.msgs(t2, ALLOWED, "không phản hồi")
        r.add("I2b", "Lệnh không phản hồi", "Mạng giả lập làm lệnh tới ESP32 chậm 13 s, gõ /phun_tat",
              "10 s: báo không phản hồi; ~13 s: “ℹ️ Phản hồi trễ – ✅ ESP32 đã thực hiện …”; thống kê late = 1",
              late and to2 and (s.ctx("cmdStats") or {}).get("late") == 1,
              f"quá hạn sau {to2[0]['t'] - t2:.1f} s, phản hồi trễ sau {late[0]['t'] - t2:.1f} s: {short(late[0]['text'], 100)}" if late and to2 else f"{late} {to2}")
        s.dev.net["cmd_delay"] = 0
    except Exception:
        r.add("S3", "lỗi", "", "", False, traceback.format_exc()[-400:])
    finally:
        if br: br.close()
        if pw: pw.stop()
        s.close()
    return r.rows


# ------------------------------------------------------------------ S4: I3 lệnh lặp + I4 mất bản tin / trễ cao
def s4():
    r = R("S4"); s = Stack("S4_I3_I4_lap_mat_ban_tin", FLOW, FW, E2E, cfg_patch=DAY)
    try:
        boot(s)
        s.dev.net["dup_cmd"] = True
        t0 = time.time(); m0 = ts()
        s.tg.say("/capnuoc_mo", ALLOWED)
        time.sleep(4)
        on = [p for t, tp, p in s.dev.pubs if t >= t0 and tp.endswith("/event") and "FILL_ON" in p]
        acks = [p for t, tp, p in s.dev.pubs if t >= t0 and tp.endswith("/cmd/ack") and '"ping"' not in p]
        lg = s.logs(None, "ACK", m0)
        r.add("I3", "Lệnh lặp (QoS 1)", "Mạng giả lập giao mỗi lệnh 2 lần (như broker gửi lại QoS 1), gõ /capnuoc_mo",
              "ESP32 mở van đúng 1 lần (1 event FILL_ON), lần 2 trả “(lệnh lặp – không thực hiện lại)”; Node-RED không lỗi, thống kê thực hiện tăng 1",
              len(on) == 1 and len(acks) == 2 and "lệnh lặp" in acks[1] and (s.ctx("cmdStats") or {}).get("ok") == 1,
              f"FILL_ON ×{len(on)}, ack ×{len(acks)}; ack 2: {json.loads(acks[1])['msg'] if len(acks) > 1 else ''}; nhật ký: {[e['msg'][:40] for e in lg]}")
        s.dev.net["dup_cmd"] = False
        s.tg.say("/capnuoc_dong", ALLOWED); time.sleep(3)
        # I4: mất 10 % telemetry + trễ cao 300 ± 200 ms trong 3 phút
        link0 = dict(s.ctx("link") or {})
        s.dev.net.update(delay=300, jitter=200, drop_tel=0.10)
        t1 = time.time(); m1 = ts()
        time.sleep(180)
        s.dev.net.update(delay=120, jitter=60, drop_tel=0.0)
        time.sleep(35)   # ít nhất 1 lần ping sau khi hết trễ cao
        L = s.ctx("link") or {}
        lost = L.get("lost", 0) - link0.get("lost", 0)
        dropped = s.dev.dropped["tel"]
        rx = L.get("rx", 0) - link0.get("rx", 0)
        silent = s.logs("DEVICE_SILENT", None, m1)
        e = s.ctx("e2e") or {}
        r.add("I4", "Mất bản tin / trễ cao", "Mạng giả lập 3 phút: mất 10 % telemetry, trễ 300 ± 200 ms mỗi chiều",
              "Node-RED đếm đúng số bản tin mất theo seq (= số bản tin mạng giả lập đã bỏ); không báo nhầm mất tín hiệu (R7)",
              lost == dropped and dropped > 0 and not silent,
              f"Mạng bỏ {dropped} telemetry; Node-RED đếm mất {lost}/{rx + lost} ({(lost / (rx + lost) * 100 if rx + lost else 0):.1f} %); "
              f"DEVICE_SILENT ×{len(silent)}; khứ hồi p95 {e.get('rtt', {}).get('p95')} ms")
        seen_warn = [x for x in s.logs("SEQ_GAP", None, m1)]
        r.add("I4b", "Mất bản tin / trễ cao", "Xem nhật ký Node-RED trong lúc mất bản tin",
              "Có dòng NET SEQ_GAP (tối đa 1 dòng/phút, không ngập nhật ký)",
              1 <= len(seen_warn) <= 4, f"{len(seen_warn)} dòng SEQ_GAP: {seen_warn[0]['msg'] if seen_warn else ''}")
    except Exception:
        r.add("S4", "lỗi", "", "", False, traceback.format_exc()[-400:])
    finally:
        s.close()
    return r.rows


# ------------------------------------------------------------------ S5: I5 Node-RED khởi động lại giữa ngày (giữ bộ đếm R6)
def s5():
    r = R("S5"); s = Stack("S5_I5_NodeRED_khoi_dong_lai", FLOW, FW, E2E, cfg_patch=DAY)
    try:
        boot(s)
        t0 = time.time(); m0 = ts()
        s.dev.send("@t 36"); s.dev.send("@h 40")
        # phun đợt 1 (30 s) xong thì chờ file lưu (30 s/lần) rồi tắt Node-RED
        s.wait(lambda: [e for e in s.logs("STATE_CHANGE", None, m0) if "SPRAYING -> PAUSE" in e["msg"]], 60)
        time.sleep(32)
        saved = json.load(open(os.path.join(s.out, "log", "phunsuong-state.json")))
        t_rs = time.time()
        s.restart_nodered()
        rest = s.wait(lambda: s.logs("STATE_RESTORE"), 20)
        d = s.ctx("daily") or {}
        r.add("I5a", "Node-RED khởi động lại", "36 °C / 40 %: phun 1 đợt 30 s, rồi tắt và chạy lại Node-RED",
              "Nhật ký STATE_RESTORE; bộ đếm hôm nay đọc lại từ phunsuong-state.json (không về 0)",
              rest and d.get("spraySec", 0) >= 28,
              f"{rest[0]['msg']} | sau khởi động lại: daily.spraySec = {round(d.get('spraySec', 0))} s" if rest else f"saved={saved}")
        on_ok = s.wait(lambda: s.ctx("online") is True, 10)
        t_c = time.time()
        s.tg.say("/capnuoc_mo", ALLOWED)
        okc = s.wait(lambda: s.tg.msgs(t_c, ALLOWED, "ESP32 đã thực hiện"), 10)
        r.add("I5c", "Node-RED khởi động lại", "Ngay sau khi Node-RED chạy lại (ESP32 không khởi động lại), gõ /capnuoc_mo",
              "Node-RED nhận đúng ESP32 đang online (bản tin status retained không bị bỏ), lệnh đi xuống và có ✅",
              on_ok and okc, f"online={s.ctx('online')} sau {t_c - t_rs:.0f} s; {short(okc[0]['text'], 90) if okc else 'không có ✅'}")
        s.tg.say("/capnuoc_dong", ALLOWED)
        lim = s.wait(lambda: s.logs("DAILY_LIMIT", "ALERT"), 120)
        spray_total = None
        if lim:
            on = [t for t, p, v in s.dev.pins if p == 26 and v == 1]
            off = [t for t, p, v in s.dev.pins if p == 26 and v == 0]
            spray_total = round(sum(max(0, min([o for o in off if o > a] or [time.time()]) - a) for a in on))
        r.add("I5b", "Node-RED khởi động lại", "Để hệ thống tiếp tục phun",
              "R6 chạm hạn mức khi TỔNG cả ngày (trước + sau khởi động lại) đạt 60 s, không phải 60 s tính lại từ đầu",
              lim and spray_total is not None and spray_total <= 70,
              f"{lim[0]['msg']} | bơm thực chạy tổng {spray_total} s (relay); Node-RED khởi động lại sau {t_rs - t0:.0f} s" if lim else "không chạm hạn mức")
    except Exception:
        r.add("S5", "lỗi", "", "", False, traceback.format_exc()[-400:])
    finally:
        s.close()
    return r.rows


# ------------------------------------------------------------------ S6: I6 ESP32 khởi động lại ban đêm + lệnh vào giờ bị lỡ
def s6():
    r = R("S6"); s = Stack("S6_I6_ESP32_khoi_dong_lai", FLOW, FW, E2E, cfg_patch=DAY)
    try:
        boot(s)
        s.dev.send("@t 36"); s.dev.send("@h 40")   # trời nóng: nếu ESP32 về AUTO sẽ phun ngay
        time.sleep(3)
        s.inject("ps26000000000014")              # Demo: ngoài giờ
        s.wait(lambda: (s.ctx("state") or {}).get("hold") is True, 15)
        time.sleep(3)
        m0 = ts(); t0 = time.time()
        s.reboot_device(FW, 1.0, ["@t 36", "@h 40"])
        rb = s.wait(lambda: s.logs("DEVICE_REBOOT", None, m0), 30)
        sync = s.wait(lambda: [e for e in s.logs("RESYNC", None, m0) if "Ngoài giờ" in e["msg"]], 30)
        held = s.wait(lambda: (s.ctx("state") or {}).get("hold") is True and (s.ctx("state") or {}).get("mode") == "MANUAL", 20)
        on = [t for t, p, v in s.dev.pins if p == 26 and v == 1 and t >= t0]
        off = [t for t, p, v in s.dev.pins if p == 26 and v == 0 and t >= t0]
        pumped = round(sum((min([o for o in off if o > a] or [time.time()]) - a) for a in on), 1)
        r.add("I6a", "ESP32 khởi động lại", "Ban đêm (nút “Demo: ngoài giờ”), 36 °C; ESP32 mất điện rồi chạy lại (về AUTO)",
              "Node-RED phát hiện DEVICE_REBOOT (seq về 1), SYNC gửi lại spray=off + hold trong vài giây; bơm không chạy hoặc chạy rất ngắn",
              rb and sync and held and pumped < 10,
              f"{rb[0]['msg'][:70]}… | SYNC sau {(time.mktime(time.strptime(sync[0]['time'], '%Y-%m-%d %H:%M:%S')) - t0):.0f} s: {sync[0]['msg'][:60]}… | bơm chạy {pumped} s trước khi bị giữ lại"
              if rb and sync else f"rb={rb} sync={sync}")
        # I6b: lệnh "vào giờ" bị mất trên mạng -> ESP32 kẹt MANUAL ban ngày -> SYNC bù
        s.dev.net["drop_cmd"] = True
        m1 = ts(); t1 = time.time()
        s.inject("ps26000000000013")              # Demo: vào giờ (lệnh mode=auto bị mất)
        time.sleep(3)
        s.dev.net["drop_cmd"] = False
        sync2 = s.wait(lambda: [e for e in s.logs("RESYNC", None, m1) if "Trong giờ" in e["msg"]], 75)
        auto = s.wait(lambda: (s.ctx("state") or {}).get("mode") == "AUTO", 15)
        r.add("I6b", "Lệnh vào giờ bị lỡ", "Mạng chặn lệnh mode=auto lúc bấm “Demo: vào giờ hoạt động” (ESP32 vẫn giữ MANUAL ban ngày)",
              "Trong ≤ 60 s SYNC phát hiện “trong giờ mà còn giữ MANUAL” và gửi lại AUTO; ESP32 về AUTO",
              sync2 and auto, f"sau {time.time() - t1:.0f} s: {sync2[0]['msg']}" if sync2 else "không bù lệnh")
    except Exception:
        r.add("S6", "lỗi", "", "", False, traceback.format_exc()[-400:])
    finally:
        s.close()
    return r.rows


# ------------------------------------------------------------------ S7: I7 broker khởi động lại + I8 Telegram API sập
def s7():
    r = R("S7"); s = Stack("S7_I7_I8_broker_Telegram", FLOW, FW, E2E, cfg_patch=DAY)
    try:
        boot(s)
        t0 = time.time(); m0 = ts()
        s.stop_broker()
        time.sleep(20)
        tb = time.time()
        s.start_broker()
        # cả ESP32 và Node-RED phải tự kết nối lại; Node-RED nhận telemetry mới
        rx0 = (s.ctx("link") or {}).get("rx", 0)
        back = s.wait(lambda: (s.ctx("link") or {}).get("rx", 0) > rx0 + 1, 120, every=0.5)
        t_back = time.time()
        t2 = time.time()
        s.tg.say("/phun_bat", ALLOWED)
        okc = s.wait(lambda: s.tg.msgs(t2, ALLOWED, "ESP32 đã thực hiện"), 15)
        r.add("I7", "Broker khởi động lại", "Tắt broker MQTT 20 s rồi bật lại",
              "ESP32 và Node-RED tự kết nối lại, telemetry chạy tiếp, lệnh Telegram thực hiện được",
              back and okc, f"Có dữ liệu lại sau {t_back - tb:.0f} s kể từ lúc broker chạy lại; /phun_bat: {short(okc[0]['text'], 70) if okc else 'lỗi'}")
        METRICS["broker_recover_s"] = round(t_back - tb)
        s.tg.say("/phun_tat", ALLOWED); time.sleep(3)
        # I8a: Telegram sập 12 s đúng lúc có cảnh báo -> gửi lại thành công
        s.tg.down_until = time.time() + 12
        t3 = time.time()
        s.dev.send("@d 95")
        got = s.wait(lambda: s.tg.msgs(t3, ALLOWED, "BỒN CẠN"), 40)
        fails = [f for f in s.tg.failed if f["t"] >= t3 and "BỒN CẠN" in f["text"]]
        r.add("I8a", "Telegram API lỗi", "Telegram API trả 502 trong 12 s, đúng lúc kéo HC-SR04 95 cm",
              "Tin “BỒN CẠN” không mất: gửi lại (5 s, 10 s) và tới nơi khi API hồi phục",
              got and fails, f"Lần gửi lỗi: {len(fails)}; tới nơi sau {got[0]['t'] - t3:.0f} s" if got else f"fails={len(fails)}")
        s.dev.send("@d 40"); time.sleep(8)
        # I8b: sập 40 s -> hết 3 lần thì ghi TG_SEND_FAIL, sau đó hệ thống chạy tiếp
        s.tg.down_until = time.time() + 40
        t4 = time.time(); m4 = ts()
        s.dev.send("@ao 800"); s.dev.send("@do 0")
        fl = s.wait(lambda: s.logs("TG_SEND_FAIL", None, m4), 40)
        s.dev.send("@ao 3500"); s.dev.send("@do 1")
        time.sleep(max(0, s.tg.down_until - time.time()) + 8)
        t5 = time.time()
        s.tg.say("/trangthai", ALLOWED)
        okk = s.wait(lambda: s.tg.msgs(t5, ALLOWED, "Trạng thái dàn phun"), 30)
        r.add("I8b", "Telegram API lỗi", "Telegram API sập 40 s (lâu hơn 3 lần gửi lại), có cảnh báo mưa",
              "Sau 3 lần thất bại ghi NET TG_SEND_FAIL; khi API hồi phục bot nhận lệnh lại bình thường (/trangthai)",
              fl and okk, f"{fl[0]['msg']} | /trangthai sau hồi phục: {'OK' if okk else 'lỗi'}" if fl else "không có TG_SEND_FAIL")
    except Exception:
        r.add("S7", "lỗi", "", "", False, traceback.format_exc()[-400:])
    finally:
        s.close()
    return r.rows


# ------------------------------------------------------------------ S8: chạy dài 20 phút
def s8():
    r = R("S8"); s = Stack("S8_chay_dai_20_phut", FLOW, FW, E2E, cfg_patch=DAY + [("dailySprayLimitS: 60,", "dailySprayLimitS: 3600,")])
    rnd = random.Random(26)
    try:
        boot(s, net=dict(delay=120, jitter=60, drop_tel=0.01))
        T = 20 * 60
        t0 = time.time()
        sent, okc, events = 0, 0, []
        next_sensor, next_cmd = t0 + 10, t0 + 30
        net_drops = [t0 + 6 * 60, t0 + 13 * 60]
        drops_done = 0
        cmd_list = ["/phun_bat", "/phun_tat", "/capnuoc_mo", "/capnuoc_dong", "/tudong", "/trangthai"]
        while time.time() - t0 < T:
            now = time.time()
            if now >= next_sensor:
                k = rnd.choice(["t", "h", "d", "rain"])
                if k == "t": s.dev.send(f"@t {rnd.choice([28, 31, 33, 36, 39])}")
                elif k == "h": s.dev.send(f"@h {rnd.choice([40, 55, 65, 75])}")
                elif k == "d": s.dev.send(f"@d {rnd.choice([30, 40, 55, 70, 78])}")
                else:
                    s.dev.send("@ao 800"); s.dev.send("@do 0"); events.append("mưa")
                    s.dev.send("@note tạnh sau 15 s")
                    threading_stop = now + 15
                    s.wait(lambda: time.time() > threading_stop, 16, every=1)
                    s.dev.send("@ao 3500"); s.dev.send("@do 1")
                next_sensor = now + rnd.uniform(20, 40)
            if drops_done < 2 and now >= net_drops[drops_done]:
                s.dev.send("net0"); time.sleep(20); s.dev.send("net1"); drops_done += 1
                s.wait(lambda: s.ctx("online") is True, 40)
                continue
            if now >= next_cmd:
                c = rnd.choice(cmd_list)
                tc = time.time()
                s.tg.say(c, ALLOWED)
                if c != "/trangthai":
                    sent += 1
                    rep = s.wait(lambda: [m for m in s.tg.msgs(tc, ALLOWED) if "ESP32 đã thực hiện" in m["text"] or "ESP32 từ chối" in m["text"]], 15, every=0.2)
                    okc += bool(rep)
                next_cmd = time.time() + rnd.uniform(60, 120)
            time.sleep(1)
        time.sleep(5)
        e = s.ctx("e2e") or {}
        L, C, Rt = e.get("link", {}), e.get("cmd", {}), e.get("rtt", {})
        nrlog = open(os.path.join(s.out, "node-red.log")).read()
        errors = [l for l in nrlog.splitlines() if "[error]" in l]
        METRICS["soak"] = {"minutes": 20, "link": L, "cmd": C, "rtt": Rt, "tg_cmds": sent, "tg_ok": okc,
                           "nodered_errors": len(errors), "reboots": L.get("reboots")}
        r.add("SOAK", "Chạy dài", "20 phút: cảm biến đổi ngẫu nhiên 20–40 s/lần (có mưa), lệnh Telegram 1–2 phút/lần, mạng 120 ± 60 ms mất 1 % telemetry, 2 lần mất Wi-Fi 20 s",
              "Mọi lệnh gửi khi online đều có kết quả; 0 lệnh quá hạn; bản tin mất ≈ 1 %; 0 lần khởi động lại; 0 lỗi trong log Node-RED",
              okc == sent and C.get("timeout", 0) == 0 and L.get("reboots", 0) == 0 and not errors,
              f"Telegram {okc}/{sent} lệnh có kết quả; Node-RED: lệnh {C}; bản tin nhận {L.get('rx')}, mất {L.get('lost')} ({L.get('lossPct')} %); "
              f"khứ hồi ping p50/p95 {Rt.get('p50')}/{Rt.get('p95')} ms (n={Rt.get('n')}); lỗi Node-RED {len(errors)}")
    except Exception:
        r.add("S8", "lỗi", "", "", False, traceback.format_exc()[-400:])
    finally:
        s.close()
    return r.rows


SCEN = {"S1": s1, "S2": s2, "S3": s3, "S4": s4, "S5": s5, "S6": s6, "S7": s7, "S8": s8}
todo = [k for k in SCEN if not ONLY or k in ONLY]
order = {k: i for i, k in enumerate(SCEN)}
todo.sort(key=lambda k: 0 if k == "S8" else 1)   # chạy dài khởi động trước
rows = []
with ThreadPoolExecutor(max_workers=4) as ex:
    for res in ex.map(lambda k: SCEN[k](), todo):
        rows += res
pf = os.path.join(OUT, "results_e2e8.json")
prev = []
if ONLY and os.path.exists(pf):
    prev = [x for x in json.load(open(pf, encoding="utf-8")) if x["scenario"] not in todo]
allrows = sorted(prev + rows, key=lambda x: order.get(x["scenario"], 99))
json.dump(allrows, open(pf, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
mf = os.path.join(OUT, "metrics_e2e8.json")
old = json.load(open(mf)) if ONLY and os.path.exists(mf) else {}
old.update(METRICS)
json.dump(old, open(mf, "w"), ensure_ascii=False, indent=1)
print(f"\nTổng: {sum(x['ok'] for x in allrows)}/{len(allrows)} ĐẠT")
