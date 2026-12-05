#!/usr/bin/env python3
"""Tuần 9 – kiểm thử đối chiếu cảnh báo. Chạy cùng kịch bản trên bản tuần 8 (đối chứng) và bản tuần 9.
Dùng: python3 test_e2e9.py <thư mục evidence>"""
import json, os, sys, time, traceback
from concurrent.futures import ThreadPoolExecutor
os.environ["TZ"] = "Asia/Ho_Chi_Minh"; time.tzset()
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from e2elib import Stack, ALLOWED  # noqa: E402

OUT = sys.argv[1]; os.makedirs(OUT, exist_ok=True)
DAY = [("scheduleStartHour: 8,", "scheduleStartHour: 0,"), ("scheduleEndHour: 18,", "scheduleEndHour: 24,")]
NET = dict(delay=120, jitter=60)
VERS = {"t8": ("../../flow-phunsuong-tuan8-nhom07.json", "../sim/fw_v51"),
        "t9": ("../../flow-phunsuong-tuan9-nhom07.json", "../sim/fw_v52")}


def boot(s, fw):
    s.start_device(fw, (), NET)
    s.wait(lambda: s.ctx("online") is True and s.ctx("state") and s.ctx("telemetry"), 30)
    time.sleep(7)


def active(s):
    return set((s.ctx("activeAlerts") or {}).keys())


def i9(ver):
    flow, fw = VERS[ver]; s = Stack(f"I9_{ver}_canh_bao_luc_mat_mang", flow, fw, OUT, cfg_patch=DAY)
    try:
        boot(s, fw)
        s.dev.send("net0"); s.wait(lambda: s.ctx("online") is False, 30)
        s.dev.send("@d 95"); time.sleep(6)
        t0 = time.time(); s.dev.send("net1")
        ok = s.wait(lambda: "TANK_DRY" in active(s), 40)
        tg = s.tg.msgs(t0, ALLOWED, "BỒN CẠN")
        return bool(ok and tg), f"sau khi có mạng lại: TANK_DRY {'có' if ok else 'KHÔNG có'} trên Node-RED" + (f" ({time.time() - t0:.0f} s), Telegram: {tg[0]['text'].splitlines()[1][:90]}" if ok and tg else "; Telegram không nhận tin bồn cạn")
    finally:
        s.close()


def i10(ver):
    flow, fw = VERS[ver]; s = Stack(f"I10_{ver}_het_canh_bao_luc_mat_mang", flow, fw, OUT, cfg_patch=DAY)
    try:
        boot(s, fw)
        s.dev.send("@d 95"); s.wait(lambda: "TANK_DRY" in active(s), 20)
        s.dev.send("net0"); s.wait(lambda: s.ctx("online") is False, 30)
        s.dev.send("@d 40"); time.sleep(6)
        t0 = time.time(); s.dev.send("net1")
        gone = s.wait(lambda: s.ctx("online") is True and "TANK_DRY" not in active(s), 40)
        tg = s.tg.msgs(t0, ALLOWED, "Hết cảnh báo bồn cạn")
        return bool(gone and tg), (f"TANK_DRY đã xóa sau {time.time() - t0:.0f} s; Telegram: {tg[0]['text'][:70]}" if gone and tg
                                   else f"sau 40 s Node-RED vẫn giữ cảnh báo: {sorted(active(s))}")
    finally:
        s.close()


def i11(ver):
    flow, fw = VERS[ver]; s = Stack(f"I11_{ver}_NodeRED_khoi_dong_lai_khi_co_canh_bao", flow, fw, OUT, cfg_patch=DAY)
    try:
        boot(s, fw)
        s.dev.send("@d 95"); s.wait(lambda: "TANK_DRY" in active(s), 20)
        t0 = time.time(); s.restart_nodered()
        ok = s.wait(lambda: "TANK_DRY" in active(s), 15)
        return bool(ok), (f"sau khởi động lại {time.time() - t0:.0f} s: cảnh báo đang hiệu lực {sorted(active(s))}" if ok
                          else f"15 s sau khởi động lại: cảnh báo đang hiệu lực = {sorted(active(s))} (Dashboard không còn dải Bồn cạn)")
    finally:
        s.close()


def i12(ver):
    flow, fw = VERS[ver]; s = Stack(f"I12_{ver}_canh_bao_khong_trung", flow, fw, OUT, cfg_patch=DAY)
    try:
        boot(s, fw)
        s.dev.send("@t 36"); s.dev.send("@h 40")
        s.wait(lambda: (s.ctx("state") or {}).get("state") == "SPRAYING", 20)
        t0 = time.time(); s.dev.send("@d 95"); s.wait(lambda: "TANK_DRY" in active(s), 20); time.sleep(8)
        s.dev.send("@d 40"); s.wait(lambda: "TANK_DRY" not in active(s), 20); time.sleep(8)
        a = len(s.logs(code="TANK_DRY", typ="ALERT")); c = len(s.logs(code="TANK_DRY", typ="ALERT_CLEAR"))
        tg = len(s.tg.msgs(t0, ALLOWED, "BỒN CẠN"))
        ok = a == 1 and c == 1 and tg == 1
        return ok, f"nhật ký: ALERT TANK_DRY ×{a}, ALERT_CLEAR ×{c}; Telegram BỒN CẠN ×{tg}"
    finally:
        s.close()


CASES = [("I9", "Cảnh báo xảy ra lúc ESP32 mất mạng", "net0 → kéo HC-SR04 95 cm (bồn cạn) → net1",
          "Sau khi có mạng lại Node-RED có cảnh báo TANK_DRY, Telegram nhận tin BỒN CẠN", i9),
         ("I10", "Cảnh báo hết lúc ESP32 mất mạng", "Bồn cạn (có cảnh báo) → net0 → kéo về 40 cm → net1",
          "Sau khi có mạng lại Node-RED xóa TANK_DRY, Telegram nhận ✅ Hết cảnh báo", i10),
         ("I11", "Node-RED khởi động lại khi có cảnh báo", "Bồn cạn (có cảnh báo) → tắt và chạy lại Node-RED",
          "Sau khởi động lại vẫn có cảnh báo TANK_DRY (Dashboard, /canhbao, R13 nhắc lại)", i11),
         ("I12", "Cảnh báo không bị ghi trùng khi đang online", "Đang phun (36 °C / 40 %) → kéo HC-SR04 95 cm → về 40 cm",
          "Nhật ký Node-RED có đúng 1 ALERT và 1 ALERT_CLEAR TANK_DRY, Telegram 1 tin BỒN CẠN (đối chiếu không ghi trùng)", i12)]
jobs = [(c, v) for c in CASES for v in ("t8", "t9")]
rows = {}
def run(job):
    (cid, grp, steps, exp, fn), ver = job
    try:
        ok, txt = fn(ver)
    except Exception:
        ok, txt = False, traceback.format_exc()[-300:]
    print(f"{cid} {ver}: {'ĐẠT' if ok else 'KHÔNG ĐẠT'} – {txt}", flush=True)
    return cid, ver, ok, txt
with ThreadPoolExecutor(max_workers=4) as ex:
    for cid, ver, ok, txt in ex.map(run, jobs):
        rows.setdefault(cid, {})[ver] = (ok, txt)
res = []
for cid, grp, steps, exp, fn in CASES:
    res.append({"id": cid, "group": grp, "steps": steps, "expect": exp, "ok": rows[cid]["t9"][0], "actual": rows[cid]["t9"][1],
                "baseline_ok": rows[cid]["t8"][0], "baseline": rows[cid]["t8"][1], "scenario": "W9"})
json.dump(res, open(os.path.join(OUT, "results_e2e9.json"), "w"), ensure_ascii=False, indent=1)
print("Tuần 9:", sum(r["ok"] for r in res), "/", len(res), "ĐẠT; bản tuần 8:", sum(r["baseline_ok"] for r in res), "/", len(res))
