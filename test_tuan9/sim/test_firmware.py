#!/usr/bin/env python3
"""Kiểm thử firmware V5 trên PC: chạy main.cpp thật với phần cứng giả lập (harness.cpp).
Mỗi kịch bản = các bước giống thao tác trên Wokwi (kéo DHT22, HC-SR04, biến trở mưa, công tắc, gửi lệnh MQTT).
Kết quả: in bảng ĐẠT/KHÔNG ĐẠT, lưu log từng kịch bản vào thư mục evidence/firmware/ và results_fw.json.
Dùng: python3 test_firmware.py <file chạy firmware> <thư mục evidence>
"""
import json, os, re, subprocess, sys

FW = sys.argv[1] if len(sys.argv) > 1 else "./fw_v5"
OUT = sys.argv[2] if len(sys.argv) > 2 else "evidence"
os.makedirs(os.path.join(OUT, "firmware"), exist_ok=True)
BASE = "phunsuong07/nhom07/garden01"
BASELINE = ["log0", "@t 28", "@h 45", "@ao 3500", "@do 1", "@d 40", "@run 6"]


class Run:
    def __init__(self, steps):
        script = "\n".join(BASELINE + steps) + "\n"
        self.raw = subprocess.run([FW], input=script, capture_output=True, text=True, timeout=120).stdout
        self.serial, self.pubs = [], []
        for line in self.raw.splitlines():
            m = re.match(r"\[t=\s*([\d.]+)\] (.*)", line)
            if m:
                self.serial.append((float(m.group(1)), m.group(2)))
                continue
            if line.startswith("@@PUB "):
                t, r, topic, payload = line[6:].split("\t", 3)
                try:
                    payload = json.loads(payload)
                except ValueError:
                    pass
                self.pubs.append((float(t), topic[len(BASE) + 1:], payload))

    def events(self, code=None, typ=None):
        return [(t, p) for t, k, p in self.pubs if k == "event" and isinstance(p, dict)
                and (code is None or p.get("code") == code) and (typ is None or p.get("type") == typ)]

    def acks(self):
        return [(t, p) for t, k, p in self.pubs if k == "cmd/ack"]

    def last_state(self, before=1e9):
        st = [p for t, k, p in self.pubs if k == "state" and t <= before]
        return st[-1] if st else {}

    def serial_has(self, text):
        return [(t, s) for t, s in self.serial if text in s]


results = []


def case(cid, group, steps_desc, expect, steps, check):
    r = Run(steps)
    with open(os.path.join(OUT, "firmware", f"{cid}.log"), "w", encoding="utf-8") as f:
        f.write(f"# {cid} – {group}\n# Bước: {steps_desc}\n# Mong đợi: {expect}\n\n")
        f.write("\n".join(BASELINE + steps) + "\n\n----- Kết quả chạy -----\n" + r.raw)
    try:
        ok, actual = check(r)
    except Exception as e:  # lỗi khi kiểm tra = không đạt
        ok, actual = False, f"Lỗi kiểm tra: {e!r}"
    results.append({"id": cid, "group": group, "steps": steps_desc, "expect": expect,
                    "actual": actual, "ok": bool(ok)})
    print(f"{'ĐẠT ' if ok else 'LỖI '} {cid:6s} {actual}")


def fmt_ev(t, p):
    return f"t={t:.0f}s {p.get('code')}: {p.get('msg')}"


def state_changes(r):
    return [(t, p["msg"]) for t, p in r.events("STATE_CHANGE")]


# ---------------- R9 – mức phun theo nhiệt độ ----------------
def chk_level(lv, spray, pause):
    def f(r):
        sc = state_changes(r)
        start = [(t, m) for t, m in sc if "-> SPRAYING" in m]
        pauses = [t for t, m in sc if "SPRAYING -> PAUSE" in m]
        idles = [t for t, m in sc if "PAUSE -> IDLE" in m]
        st = [p for t, k, p in r.pubs if k == "state" and p.get("state") == "SPRAYING"]
        lv_seen = max(p.get("sprayLv", 0) for p in st) if st else 0
        ups = r.events("SPRAY_LEVEL_UP")
        if not (start and pauses and idles):
            return False, f"Thiếu chuyển trạng thái: {sc}"
        t_on = start[0][0]
        dur_spray = pauses[0] - t_on
        dur_pause = idles[0] - pauses[0]
        ok = lv_seen == lv and abs(dur_spray - spray) <= 3 and abs(dur_pause - pause) <= 3
        txt = (f"Mức {lv_seen}: phun {dur_spray:.0f}s, nghỉ {dur_pause:.0f}s"
               + (f"; {ups[0][1]['msg']}" if ups else "") + f" | {start[0][1]}")
        return ok, txt
    return f


case("R9a", "R9 Mức phun", "DHT22 33 °C / 40 %", "Phun mức 1: 15 s phun, 20 s nghỉ",
     ["@t 33", "@h 40", "@run 50"], chk_level(1, 15, 20))
case("R9b", "R9 Mức phun", "DHT22 36 °C / 40 %", "Phun mức 2: 30 s phun, 15 s nghỉ",
     ["@t 36", "@h 40", "@run 60"], chk_level(2, 30, 15))
case("R9c", "R9 Mức phun", "DHT22 39 °C / 40 %", "Phun mức 3: 40 s phun, 10 s nghỉ",
     ["@t 39", "@h 40", "@run 65"], chk_level(3, 40, 10))


def chk_up(r):
    ups = r.events("SPRAY_LEVEL_UP")
    sc = state_changes(r)
    t_on = [t for t, m in sc if "-> SPRAYING" in m][0]
    t_p = [t for t, m in sc if "SPRAYING -> PAUSE" in m][0]
    ok = bool(ups) and "mức 3" in ups[-1][1]["msg"] and abs((t_p - t_on) - 40) <= 3
    return ok, (f"{fmt_ev(*ups[-1])}; đợt kéo dài {t_p - t_on:.0f}s" if ups else f"Không nâng mức: {sc}")


case("R9d", "R9 Mức phun", "33 °C bắt đầu phun mức 1, sau 6 s kéo DHT22 lên 39 °C",
     "Nâng lên mức 3 giữa đợt (SPRAY_LEVEL_UP), đợt kéo dài 40 s",
     ["@t 33", "@h 40", "@run 12", "@t 39", "@run 50"], chk_up)


def chk_cool_stop(r):
    sc = state_changes(r)
    idle = [(t, m) for t, m in sc if "SPRAYING -> IDLE" in m]
    return bool(idle) and "đã mát" in idle[0][1], (idle[0][1] if idle else str(sc))


case("R9e", "R9 Mức phun", "Đang phun mức 3 (39 °C), hạ DHT22 xuống 29 °C",
     "Dừng ngay theo R1 (đã mát), không chờ hết đợt",
     ["@t 39", "@h 40", "@run 12", "@t 29", "@run 12"], chk_cool_stop)

# ---------------- R10 – tiết kiệm nước ----------------


def chk_r10(r):
    sc = [m for t, m in state_changes(r) if "-> SPRAYING" in m]
    ok = bool(sc) and "R9 mức 1" in sc[0] and "R10" in sc[0]
    return ok, sc[0] if sc else "Không phun"


case("R10a", "R10 Tiết kiệm nước", "HC-SR04 78 cm (bồn 27,5 %), DHT22 39 °C / 40 %",
     "Chỉ phun mức 1 (15 s), log ghi R10 bồn < 30 %",
     ["@d 78", "@run 6", "@t 39", "@h 40", "@run 20"], chk_r10)


def chk_r10b(r):
    sc = [m for t, m in state_changes(r) if "-> SPRAYING" in m]
    ok = len(sc) >= 2 and "mức 1" in sc[0] and "R10" in sc[0] and "mức 3" in sc[1] and "R10" not in sc[1]
    return ok, " || ".join(sc[:2])


case("R10b", "R10 Tiết kiệm nước", "Như R10a; trong lúc nghỉ kéo HC-SR04 lên 50 cm (62,5 %)",
     "Đợt sau phun lại mức 3",
     ["@d 78", "@run 6", "@t 39", "@h 40", "@run 25", "@d 50", "@run 30"], chk_r10b)

# ---------------- R11 – lệnh tay có thời hạn ----------------


def chk_r11a(r):
    a = r.acks()
    to = r.events("MANUAL_SPRAY_TIMEOUT")
    back = r.events("MANUAL_TIMEOUT")
    t_cmd = a[0][0]
    ok = (a and a[0][1]["ok"] and to and abs(to[0][0] - t_cmd - 60) <= 3 and back
          and abs(back[0][0] - t_cmd - 120) <= 3 and r.last_state().get("mode") == "AUTO")
    return ok, (f"ACK: {a[0][1]['msg']} | sau {to[0][0]-t_cmd:.0f}s: {to[0][1]['msg']} | "
                f"sau {back[0][0]-t_cmd:.0f}s: {back[0][1]['msg']}") if to and back else f"ack={a} to={to} back={back}"


case("R11a", "R11 Lệnh tay có thời hạn", 'Gửi {"cmd":"spray","value":"on"} rồi để yên 130 s',
     "Bơm tự tắt sau 60 s (MANUAL_SPRAY_TIMEOUT), sau 120 s tự về AUTO (MANUAL_TIMEOUT)",
     ['@mqtt {"id":"t1","cmd":"spray","value":"on"}', "@run 130"], chk_r11a)


def chk_r11b(r):
    back = r.events("MANUAL_TIMEOUT")
    st = r.last_state()
    a = r.acks()
    ok = not back and st.get("mode") == "MANUAL" and st.get("hold") is True and st.get("manualLeftS") == -1
    return ok, f"ACK: {a[0][1]['msg']} | sau 200 s: mode={st.get('mode')}, hold={st.get('hold')}, không tự về AUTO"


case("R11b", "R11 Lệnh tay có thời hạn", 'Gửi {"cmd":"spray","value":"off","hold":true} (như luật R5 ban đêm), chờ 200 s',
     "Giữ MANUAL, không tự về AUTO",
     ['@mqtt {"id":"t2","cmd":"spray","value":"off","hold":true}', "@run 200"], chk_r11b)


def chk_r11c(r):
    back = r.events("MANUAL_TIMEOUT")
    a = r.acks()
    ok = len(a) == 2 and back and abs(back[0][0] - a[1][0] - 120) <= 3
    return ok, (f"Lệnh 2 lúc t={a[1][0]:.0f}s, về AUTO lúc t={back[0][0]:.0f}s (sau {back[0][0]-a[1][0]:.0f}s)"
                if back and len(a) == 2 else f"acks={len(a)} back={back}")


case("R11c", "R11 Lệnh tay có thời hạn", "Gửi lệnh MANUAL, sau 100 s gửi lệnh đóng van cấp",
     "Đồng hồ đếm lại: về AUTO 120 s sau lệnh thứ 2",
     ['@mqtt {"id":"t3","cmd":"mode","value":"manual"}', "@run 100",
      '@mqtt {"id":"t4","cmd":"fill","value":"off"}', "@run 130"], chk_r11c)


def chk_r11d(r):
    to = r.events("MANUAL_SPRAY_TIMEOUT")
    on = [t for t, k, p in r.pubs if k == "state" and p.get("pump")]
    return bool(to), (f"Bơm bật lúc t={on[0]:.0f}s, {fmt_ev(*to[0])}" if to else "Bơm vẫn chạy (lỗi của V4.1)")


case("R11d", "R11 Lệnh tay có thời hạn", "AUTO đang phun mức 3 (39 °C) thì gửi mode=manual",
     "Bơm không chạy mãi: tự tắt sau 60 s kể từ lúc bật (V4.1 bơm chạy không dừng)",
     ["@t 39", "@h 40", "@run 10", '@mqtt {"id":"t5","cmd":"mode","value":"manual"}', "@run 70"], chk_r11d)

# ---------------- E1 – mất nước cấp ----------------


def chk_e1a(r):
    offs = [(t, p["msg"]) for t, p in r.events("FILL_OFF")]
    nf = r.events("FILL_NO_FLOW", "ALERT")
    lk = r.events("FILL_LOCK", "ALERT")
    st = r.last_state()
    ons = r.events("FILL_ON")
    ok = len(offs) == 3 and nf and lk and st.get("fillLock") and not st.get("fill") and len(ons) == 3
    return ok, (f"Mở van {len(ons)} lần, đóng do E1 {len(offs)} lần; {fmt_ev(*nf[0])}; {fmt_ev(*lk[0])}"
                if nf and lk else f"offs={offs}")


case("E1a", "E1 Mất nước cấp", "HC-SR04 80 cm (bồn 25 %), không kéo lại (giả lập mất nước máy), chờ 270 s",
     "R3 mở van; sau 45 s không lên ≥ 2 % thì đóng + FILL_NO_FLOW; thử lại sau 60 s; hỏng 3 lần → FILL_LOCK (critical)",
     ["@d 80", "@run 270"], chk_e1a)


def chk_e1b(r):
    nf = r.events("FILL_NO_FLOW")
    off = r.events("FILL_OFF")
    ok = not nf and off and "Bồn đầy" in off[0][1]["msg"]
    return ok, f"Không cảnh báo E1; {fmt_ev(*off[0])}" if off else f"nf={nf}"


case("E1b", "E1 Mất nước cấp", "Bồn 25 %, nước vào đều (≈ 0,6 %/s) – cấp nước bình thường",
     "Không báo nhầm FILL_NO_FLOW; đầy 90 % thì R3 đóng van",
     ["@d 80", "@fillrate 0.5", "@run 140"], chk_e1b)


def chk_e1c(r):
    a = r.events("FILL_NO_FLOW", "ALERT")
    c = r.events("FILL_NO_FLOW", "ALERT_CLEAR")
    ok = a and c and c[0][0] > a[0][0]
    return ok, f"{fmt_ev(*a[0])} → {fmt_ev(*c[0])}" if a and c else f"a={a} c={c}"


case("E1c", "E1 Mất nước cấp", "Như E1a nhưng sau lần hỏng 1, nước máy có lại (nước vào khi thử lại)",
     "Lần thử lại thành công → ALERT_CLEAR FILL_NO_FLOW",
     ["@d 80", "@run 50", "@fillrate 0.5", "@run 100"], chk_e1c)


def chk_e1d(r):
    a = [p for t, p in r.acks()]
    c = r.events("FILL_LOCK", "ALERT_CLEAR")
    st = r.last_state()
    ok = a and a[-1]["ok"] and "Mở khóa" in a[-1]["msg"] and c and st.get("fill") and not st.get("fillLock")
    return ok, f"ACK: {a[-1]['msg']} | {fmt_ev(*c[0])}" if a and c else f"acks={a} c={c}"


case("E1d", "E1 Mất nước cấp", 'Sau E1a (đã FILL_LOCK) gửi {"cmd":"fill","value":"on"} (kiểm tra xong, mở tay)',
     "Mở khóa: ALERT_CLEAR FILL_LOCK, van cấp mở lại",
     ["@d 80", "@run 265", '@mqtt {"id":"t6","cmd":"fill","value":"on"}', "@run 4"], chk_e1d)


def chk_e1e(r):
    a = [p for t, p in r.acks()]
    c = r.events("FILL_LOCK", "ALERT_CLEAR")
    return (a and a[-1]["ok"] and c), (f"ACK: {a[-1]['msg']} | {fmt_ev(*c[0])}" if a and c else f"{a} {c}")


case("E1e", "E1 Mất nước cấp", 'Sau FILL_LOCK gửi {"cmd":"fillreset"}',
     "Mở khóa, AUTO tự châm lại theo R3",
     ["@d 80", "@run 265", '@mqtt {"id":"t7","cmd":"fillreset"}', "@run 4"], chk_e1e)

# ---------------- E3 – cảm biến mưa mâu thuẫn ----------------


def chk_e3a(r):
    rain = r.events("RAIN", "ALERT")
    bad = r.events("RAIN_SENSOR", "ALERT")
    clr = r.events("RAIN_SENSOR", "ALERT_CLEAR")
    pumped = any(p.get("pump") for t, k, p in r.pubs if k == "state" and t > 7)
    ok = rain and bad and clr and 28 <= bad[0][0] - rain[0][0] <= 34 and not pumped
    return ok, (f"{fmt_ev(*rain[0])}; sau {bad[0][0]-rain[0][0]:.0f}s {bad[0][1]['code']}; "
                f"{fmt_ev(*clr[0])}; không phun") if rain and bad and clr else f"rain={rain} bad={bad} clr={clr}"


case("E3a", "E3 Cảm biến mưa lệch", "Biến trở mưa để khô (AO 3500), gạt công tắc DO sang ướt, 36 °C / 40 %; sau 40 s gạt lại",
     "R2 dừng phun; sau 30 s cảnh báo RAIN_SENSOR; gạt lại → hết cảnh báo; suốt thời gian không phun",
     ["@do 0", "@t 36", "@h 40", "@run 40", "@do 1", "@run 6"], chk_e3a)


def chk_e3b(r):
    bad = r.events("RAIN_SENSOR", "ALERT")
    return bool(bad), fmt_ev(*bad[0]) if bad else "Không cảnh báo"


case("E3b", "E3 Cảm biến mưa lệch", "Biến trở mưa vặn rất ướt (AO 800), công tắc DO để khô, chờ 40 s",
     "Cảnh báo RAIN_SENSOR sau 30 s",
     ["@ao 800", "@run 40"], chk_e3b)


def chk_e3c(r):
    bad = r.events("RAIN_SENSOR")
    rain = r.events("RAIN", "ALERT")
    return (rain and not bad), (f"{fmt_ev(*rain[0])}; không có RAIN_SENSOR" if rain else "Không thấy mưa")


case("E3c", "E3 Cảm biến mưa lệch", "Mưa thật: AO 800 và DO ướt cùng lúc, chờ 60 s",
     "Chỉ có cảnh báo RAIN, KHÔNG báo nhầm RAIN_SENSOR",
     ["@ao 800", "@do 0", "@run 60"], chk_e3c)

# ---------------- Hồi quy V4.1 ----------------


def chk_reg1(r):
    sc = state_changes(r)
    ok = any("SPRAYING -> RAIN_LOCK" in m for t, m in sc) and any("RAIN_LOCK -> IDLE" in m for t, m in sc)
    return ok, " → ".join(m.split(" (")[0] for t, m in sc)


case("REG1", "Hồi quy R1–R2", "36 °C / 40 % đang phun, vặn mưa (AO 800 + DO ướt) 10 s rồi tạnh",
     "SPRAYING → RAIN_LOCK, tạnh 30 s → IDLE rồi phun lại",
     ["@t 36", "@h 40", "@run 8", "@ao 800", "@do 0", "@run 10", "@ao 3500", "@do 1", "@run 40"], chk_reg1)


def chk_reg2(r):
    a = r.acks()
    return (a and not a[0][1]["ok"] and "R4" in a[0][1]["msg"]), (a[0][1]["msg"] if a else "không có ack")


case("REG2", "Hồi quy R4", "HC-SR04 95 cm (bồn 6 %), gửi spray=on",
     "ESP32 từ chối [R4] bồn cạn, có cảnh báo TANK_DRY",
     ["@d 95", "@run 6", '@mqtt {"id":"r2","cmd":"spray","value":"on"}', "@run 2"], chk_reg2)


def chk_reg3(r):
    f = r.events("DHT_FAULT", "ALERT")
    sc = state_changes(r)
    ok = f and any("-> FAULT" in m for t, m in sc) and any("FAULT -> IDLE" in m for t, m in sc)
    return ok, " → ".join(m for t, m in sc)


case("REG3", "Hồi quy R4", "Đang phun thì ngắt DHT22 (đọc lỗi) 10 s rồi nối lại",
     "FAULT (dừng an toàn) → hết lỗi về IDLE",
     ["@t 36", "@h 40", "@run 8", "@dhtfail 1", "@run 10", "@dhtfail 0", "@run 6"], chk_reg3)


def chk_reg4(r):
    rec = r.events("MQTT_RECONNECTED")
    during = [s for t, s in r.serial if 10 < t < 50 and s.startswith("[SM]")]
    lost = r.serial_has("Giả lập mất mạng")
    ok = rec and lost and any("SPRAYING" in m for m in during)
    return ok, (f"Serial lúc mất mạng: {during[0]}; {fmt_ev(*rec[0])}" if rec and during else f"during={during}")


case("REG4", "Hồi quy mạng", "Gõ net0, kéo DHT22 36 °C / 40 % trong lúc mất mạng, 40 s sau gõ net1",
     "Luật vẫn chạy tại thiết bị khi mất mạng; net1 → MQTT_RECONNECTED",
     ["net0", "@run 4", "@t 36", "@h 40", "@run 40", "net1", "@run 6"], chk_reg4)


def chk_reg5(r):
    a = r.acks()
    return (a and not a[0][1]["ok"]), a[0][1]["msg"] if a else "không ack"


case("REG5", "Hồi quy R4", "HC-SR04 22 cm (bồn 97,5 %), gửi fill=on",
     "ESP32 từ chối [R4] bồn sắp tràn",
     ["@d 22", "@run 6", '@mqtt {"id":"r5","cmd":"fill","value":"on"}', "@run 2"], chk_reg5)

def chk_reg6(r):
    on = r.events("FILL_ON")
    st = r.last_state()
    return (on and st.get("mode") == "MANUAL" and st.get("hold")), (f"{fmt_ev(*on[0])}; mode={st.get('mode')} hold={st.get('hold')}" if on else "Không châm bồn")


case("R3h", "R3 khi MANUAL giữ", 'Gửi {"cmd":"spray","value":"off","hold":true} (như R5 ban đêm), rồi kéo HC-SR04 80 cm (25 %)',
     "Vẫn MANUAL giữ nhưng R3 tự mở van cấp (V4.1: ban đêm bồn không tự châm)",
     ['@mqtt {"id":"h1","cmd":"spray","value":"off","hold":true}', "@run 2", "@d 80", "@run 6"], chk_reg6)


def chk_reg7(r):
    on = r.events("FILL_ON")
    return (not on), ("Không tự mở van – người vận hành tự điều khiển" if not on else fmt_ev(*on[0]))


case("R3m", "R3 khi MANUAL giữ", "Gửi mode=manual (người bấm, không giữ), rồi kéo HC-SR04 80 cm",
     "R3 KHÔNG tự mở van (MANUAL do người bấm)",
     ['@mqtt {"id":"h2","cmd":"mode","value":"manual"}', "@run 2", "@d 80", "@run 10"], chk_reg7)

# ---------------- Tuần 8: truyền thông ----------------


def chk_seq(r):
    seqs = [p.get("seq") for t, k, p in r.pubs if isinstance(p, dict)]
    ok = seqs and all(isinstance(x, int) for x in seqs) and seqs == list(range(seqs[0], seqs[0] + len(seqs)))
    return ok, f"{len(seqs)} bản tin JSON, seq {seqs[0]}→{seqs[-1]} liên tục, không trùng" if ok else f"seqs={seqs[:20]}"


case("C1", "Tuần 8 – seq", "Chạy 40 s, có telemetry, state, event, ack, config",
     "Mọi bản tin JSON có seq tăng liên tục 1, 2, 3…",
     ['@mqtt {"id":"s1","cmd":"status"}', "@t 36", "@h 40", "@run 40"], chk_seq)


def chk_seq_off(r):
    seqs = [(t, p.get("seq")) for t, k, p in r.pubs if isinstance(p, dict)]
    gap = [b - a for (_, a), (_, b) in zip(seqs, seqs[1:]) if b - a != 1]
    return (not gap), "Mất mạng 20 s rồi có lại: seq vẫn liên tục (không tiêu seq lúc offline)" if not gap else f"gap={gap}"


case("C2", "Tuần 8 – seq", "Gõ net0 20 s rồi net1", "seq không nhảy cóc (bản tin không gửi được lúc offline không tính là mất)",
     ["@run 4", "net0", "@run 20", "net1", "@run 10"], chk_seq_off)


def chk_dup(r):
    acks = [p for t, p in r.acks()]
    ons = [t for t, k, p in r.pubs if k == "event" and p.get("code") == "FILL_ON"]
    offs = [t for t, k, p in r.pubs if k == "event" and p.get("code") == "FILL_OFF"]
    ok = len(acks) == 3 and "lệnh lặp" in acks[2]["msg"] and len(ons) == 1 and len(offs) == 1
    return ok, " | ".join(a["msg"] for a in acks)


case("C3", "Tuần 8 – chống lệnh lặp", 'Gửi fill=on (id d1), fill=off (id d2), rồi gửi LẠI fill=on id d1 (QoS 1 giao lặp)',
     "Lần 3 chỉ trả lại kết quả cũ “(lệnh lặp – không thực hiện lại)”, van KHÔNG mở lại",
     ["@d 50", "@run 2", '@mqtt {"id":"d1","cmd":"fill","value":"on"}', "@run 2", '@mqtt {"id":"d2","cmd":"fill","value":"off"}',
      "@run 2", '@mqtt {"id":"d1","cmd":"fill","value":"on"}', "@run 2"], chk_dup)


def chk_ping(r):
    acks = [p for t, p in r.acks()]
    st = r.last_state()
    sc = r.events("STATE_CHANGE")
    ok = acks and acks[0]["msg"] == "pong" and acks[0]["ok"] and st.get("mode") == "AUTO" and not r.serial_has("[CMD][MQTT]")
    return ok, f"ACK: {acks[0]['msg']}; mode vẫn {st.get('mode')}; Serial không in lệnh" if acks else "không ack"


case("C4", "Tuần 8 – ping", '{"cmd":"ping","id":"p1"}', "ACK pong ngay, không đổi chế độ (vẫn AUTO), không in Serial",
     ['@mqtt {"id":"p1","cmd":"ping"}', "@run 2"], chk_ping)

# ---------------- Tuần 9: state kèm danh sách cảnh báo ----------------


def chk_alerts_state(r):
    sts = [(t, p.get("alerts")) for t, k, p in r.pubs if k == "state"]
    dry = [a for t, a in sts if a and "TANK_DRY" in a]
    last = sts[-1][1] if sts else None
    big = r.serial_has("quá dài")
    ok = dry and last == [] and not big
    return ok, f"lúc bồn cạn: state.alerts = {dry[0] if dry else None}; sau khi có nước: {last}; bản tin không quá dài" if ok else f"sts={sts[-3:]} big={big}"


case("C5", "Tuần 9 – state kèm cảnh báo", "HC-SR04 95 cm (bồn cạn) 10 s rồi về 40 cm",
     "state.alerts có TANK_DRY lúc cạn (gửi ngay khi đổi), về [] khi hết; state không vượt 768 byte",
     ["@d 95", "@run 10", "@d 40", "@run 8"], chk_alerts_state)

ok = sum(r["ok"] for r in results)
print(f"\nTổng: {ok}/{len(results)} ĐẠT")
with open(os.path.join(OUT, "results_fw.json"), "w", encoding="utf-8") as f:
    json.dump(results, f, ensure_ascii=False, indent=1)
