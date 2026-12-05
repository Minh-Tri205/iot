import os, sys, time
os.environ["TZ"] = "Asia/Ho_Chi_Minh"; time.tzset()
sys.path.insert(0, '.')
from e2elib import Stack, ALLOWED
from playwright.sync_api import sync_playwright
OUT = sys.argv[1]
DAY = [("scheduleStartHour: 8,", "scheduleStartHour: 0,"), ("scheduleEndHour: 18,", "scheduleEndHour: 24,")]
s = Stack("SHOT_dashboard", "/home/claude/w8/flow-phunsuong-tuan8-nhom07.json", "/home/claude/w8/sim/fw_v51", "/tmp/shot8", cfg_patch=DAY)
pw = sync_playwright().start(); br = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
try:
    s.start_device("/home/claude/w8/sim/fw_v51", net=dict(delay=120, jitter=60, drop_tel=0.02))
    s.wait(lambda: s.ctx("online") is True and s.ctx("telemetry"), 30)
    s.dev.send("@t 33"); s.dev.send("@h 45")
    for i, c in enumerate(["/phun_bat", "/phun_tat", "/capnuoc_mo", "/capnuoc_dong", "/tudong"] * 2):
        s.tg.say(c, ALLOWED); time.sleep(16)
    time.sleep(60)
    pg = br.new_page(viewport={"width": 1440, "height": 1100})
    pg.goto(f"http://127.0.0.1:{s.nr}/dashboard/phunsuong")
    pg.wait_for_selector(".e2e .rtt-bars i", timeout=30000); time.sleep(6)
    pg.screenshot(path=os.path.join(OUT, "w8_dashboard_ket_noi_dau_cuoi.png"), full_page=True)
    pg.locator(".e2e").screenshot(path=os.path.join(OUT, "w8_the_ket_noi_dau_cuoi.png"))
    print(s.ctx("e2e"))
finally:
    br.close(); pw.stop(); s.close()
