"""Xác nhận lỗi tích hợp trên bản tuần 7 (flow tuần 7 + firmware V5) trước khi sửa ở tuần 8."""
import json, os, sys, time
os.environ["TZ"] = "Asia/Ho_Chi_Minh"; time.tzset()
sys.path.insert(0, '.')
from e2elib import Stack, ALLOWED
FLOW7, FW5, OUT = "/home/claude/w8/flow_t7.json", "/home/claude/w8/sim/fw_v5_t7", "/home/claude/w8/ev/baseline_t7"
DAY = [("scheduleStartHour: 8,", "scheduleStartHour: 0,"), ("scheduleEndHour: 18,", "scheduleEndHour: 24,")]
res = json.load(open(os.path.join(OUT, "baseline_t7.json"))) if os.path.exists(os.path.join(OUT, "baseline_t7.json")) else {}
def pumped(dev, t0):
    on = [t for t, p, v in dev.pins if p == 26 and v == 1 and t >= t0]
    off = [t for t, p, v in dev.pins if p == 26 and v == 0 and t >= t0]
    return round(sum(min([o for o in off if o > a] or [time.time()]) - a for a in on), 1)
# B1: Node-RED khởi động lại giữa ngày
if "B1" not in res:
    s = Stack("B1_t7_nodered_restart", FLOW7, FW5, OUT, cfg_patch=DAY)
    try:
        s.start_device(FW5, net=dict(delay=120, jitter=60)); s.wait(lambda: s.ctx("online") and s.ctx("telemetry"), 30); time.sleep(5)
        s.dev.send("@t 36"); s.dev.send("@h 40"); time.sleep(40)
        before = round((s.ctx("daily") or {}).get("spraySec", 0) or 0)
        s.restart_nodered(); s.wait(lambda: s.ctx("state"), 20); time.sleep(3)
        after = (s.ctx("daily") or {}).get("spraySec", 0)
        res["B1"] = f"Trước khi tắt Node-RED: đã phun {before} s; sau khi chạy lại: daily.spraySec = {after} (bộ đếm R6 về 0)"
    finally:
        s.close()
# B2: ESP32 khởi động lại ban đêm
s = Stack("B2_t7_esp32_reboot_dem", FLOW7, FW5, OUT, cfg_patch=DAY)
try:
    s.start_device(FW5, net=dict(delay=120, jitter=60)); s.wait(lambda: s.ctx("online") and s.ctx("telemetry"), 30); time.sleep(5)
    s.dev.send("@t 36"); s.dev.send("@h 40"); time.sleep(3)
    s.inject("ps26000000000014"); s.wait(lambda: (s.ctx("state") or {}).get("hold") is True, 15); time.sleep(3)
    t0 = time.time(); s.reboot_device(FW5, 1.0, ["@t 36", "@h 40"]); time.sleep(75)
    st = s.ctx("state") or {}
    res["B2"] = f"Ban đêm, ESP32 khởi động lại: 75 s sau vẫn mode={st.get('mode')}, bơm đã chạy {pumped(s.dev, t0)} s"
finally:
    s.close()
# B3: Node-RED chạy lúc ngoài giờ (lịch thật 8–18 h; lúc test là buổi tối)
s = Stack("B3_t7_nodered_start_ngoai_gio", FLOW7, FW5, OUT, cfg_patch=[("scheduleStartHour: 8,", "scheduleStartHour: 6,"), ("scheduleEndHour: 18,", "scheduleEndHour: 7,")])
try:
    s.start_device(FW5, net=dict(delay=120, jitter=60)); s.wait(lambda: s.ctx("online") and s.ctx("telemetry"), 30)
    t0 = time.time(); s.dev.send("@t 36"); s.dev.send("@h 40"); time.sleep(75)
    st = s.ctx("state") or {}
    res["B3"] = f"Ngoài giờ (phase={s.ctx('phase')}), Node-RED vừa chạy: 75 s sau ESP32 mode={st.get('mode')}, bơm đã chạy {pumped(s.dev, t0)} s, lệnh R5 gửi: {len(s.logs(None, 'CMD'))}"
finally:
    s.close()
json.dump(res, open(os.path.join(OUT, "baseline_t7.json"), "w"), ensure_ascii=False, indent=1)
print(json.dumps(res, ensure_ascii=False, indent=1))
