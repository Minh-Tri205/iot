"""Quay video demo NHÁP tuần 9: hệ thống thật (broker + Node-RED flow tuần 9 + firmware V5.2 chạy trên PC
+ Telegram giả) hiển thị trên trang studio 3 khung, chụp JPEG theo thời gian thật rồi ghép bằng ffmpeg.
Chạy: python3 studio9.py <thư mục ra>"""
import json, os, shutil, subprocess, sys, time
os.environ["TZ"] = "Asia/Ho_Chi_Minh"; time.tzset()
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../e2e"))
from e2elib import Stack, ALLOWED, BASE
from playwright.sync_api import sync_playwright

OUT = sys.argv[1] if len(sys.argv) > 1 else "out"
PREVIEW = os.environ.get("PREVIEW")          # "t1,t2,..." -> chỉ chụp vài khung PNG để xem trước
FW = "../sim/fw_v52"
FLOW = "../../flow-phunsuong-tuan9-nhom07.json"
HERE = os.path.dirname(os.path.abspath(__file__))
FR = os.path.join(OUT, "frames"); shutil.rmtree(FR, ignore_errors=True); os.makedirs(FR)

PATCH = [("scheduleStartHour: 8,", "scheduleStartHour: 0,"), ("scheduleEndHour: 18,", "scheduleEndHour: 24,"),
         ("dailySprayLimitS: 60,", "dailySprayLimitS: 600,")]   # video: không để R6 chen vào các cảnh khác
s = Stack("VIDEO", FLOW, FW, "/tmp/video9", cfg_patch=PATCH)

REC0 = [0.0]
sim = dict(t=28.0, h=45.0, ao=3500, do=1, dist=40.0)
typed, said, netup = [], [], [True]


def dev(cmd):                       # lệnh vào firmware (cảm biến giả lập hoặc gõ Serial)
    s.dev.send(cmd)
    if not cmd.startswith("@"):
        typed.append((time.time(), "> " + cmd))


def setv(**kw):
    m = dict(t="@t", h="@h", ao="@ao", do="@do", dist="@d")
    for k, v in kw.items():
        sim[k] = v; s.dev.send(f"{m[k]} {v}")


def say(text):
    said.append((time.time(), text)); s.tg.say(text, ALLOWED, "sv3_nhom07")


def net(up):
    netup[0] = up; dev("net1" if up else "net0")


CAPS = [  # (bắt đầu, tiêu đề, mô tả)
    (0, "Giới thiệu", "ESP32 + cảm biến/relay → MQTT → Node-RED → Dashboard và Telegram. Mọi khung đều là dữ liệu thật của hệ thống đang chạy."),
    (10, "Khởi động & kết nối", "ESP32 online, Dashboard nhận số đo; người dùng hỏi trạng thái qua Telegram /trangthai."),
    (24, "Tự động làm mát – R1 + R9", "Kéo DHT22 lên 36 °C / 40 %: ESP32 tự bật bơm, mức phun 2 (phun 30 s / nghỉ 15 s)."),
    (46, "Có mưa → dừng phun – R2", "Bật cảm biến mưa (AO thấp, DO ướt): bơm tắt ngay, Telegram nhận cảnh báo."),
    (80, "Điều khiển từ xa hai chiều", "Hết mưa, chờ khóa mưa 30 s; bấm Dashboard và gõ Telegram, ESP32 trả ack kèm độ trễ."),
    (158, "Bồn cạn → khóa bơm, tự châm bồn – R4 + R3", "Về AUTO, đang phun thì kéo HC-SR04 lên 95 cm: R4 tắt bơm, R3 mở van cấp, cảnh báo nghiêm trọng; bồn ≥ 20 % thì phun lại."),
    (196, "Mất mạng → chặn lệnh → đối chiếu cảnh báo (tuần 9)", "Serial net0: bấm lệnh bị chặn; trời mưa lúc mất mạng; net1: cảnh báo được bù nhờ state.alerts."),
    (262, "Báo cáo ngày & sức khỏe đầu-cuối – R12", "Telegram /baocao và /ketnoi; nhật ký Node-RED ghi đủ chuỗi sự kiện."),
]
FF = [(86, 115, 3), (182, 195, 2), (214, 236, 3)]   # đoạn tua nhanh: (từ, đến, hệ số)
END = 300


def click(page, text):
    # bấm bằng JS: iframe bị thu nhỏ bằng CSS nên Playwright tính sai điểm bấm
    loc = page.frame_locator("#ifr").get_by_role("button", name=text, exact=True).first
    x, y = loc.evaluate("el => { const b = el.getBoundingClientRect(); el.click(); return [b.left + b.width / 2, b.top + b.height / 2]; }")
    fx, fy = page.evaluate("() => { const b = document.getElementById('ifr').getBoundingClientRect(); return [b.left, b.top]; }")
    page.evaluate(f"clickAt({fx + x * 0.6778},{fy + y * 0.6778})")


def scroll(page, y):
    page.frame_locator("#ifr").locator("body").evaluate(f"() => window.scrollTo({{top:{y},behavior:'smooth'}})")


EVENTS = [
    (12, lambda p: say("/trangthai")),
    (26, lambda p: setv(t=36.0, h=40.0)),
    (48, lambda p: setv(ao=800, do=0)),
    (82, lambda p: setv(ao=3500, do=1, t=28.0, h=45.0)),
    (120, lambda p: click(p, "Bật phun")),
    (128, lambda p: say("/capnuoc_mo")),
    (138, lambda p: say("/capnuoc_dong")),
    (148, lambda p: click(p, "Tắt phun")),
    (158, lambda p: say("/tudong")),
    (162, lambda p: setv(t=36.0, h=40.0)),
    (172, lambda p: setv(dist=95.0)),
    (198, lambda p: net(False)),
    (206, lambda p: click(p, "Bật phun")),
    (212, lambda p: setv(ao=800, do=0)),
    (238, lambda p: net(True)),
    (264, lambda p: say("/baocao")),
    (272, lambda p: say("/ketnoi")),
    (277, lambda p: scroll(p, 760)),
]


def snapshot(t_rel):
    d = s.dev
    with d.lock:
        pubs, pins, ser = list(d.pubs), list(d.pins), list(d.serial)
    st = next((json.loads(p) for _, tp, p in reversed(pubs) if tp.endswith("/state")), {})
    tel = next((json.loads(p) for _, tp, p in reversed(pubs) if tp.endswith("/telemetry")), {})
    pv = {26: 0, 13: 0}
    for _, pin, v in pins:
        pv[pin] = v
    lines = [(t, l) for t, l in ser if l.strip() and not l.startswith("[PUB]") and '"ping"' not in l] + typed
    lines.sort(key=lambda x: x[0])
    lines = [l[:118] for _, l in lines[-24:]]
    chat = [dict(t=t, me=True, text=x) for t, x in said]
    chat += [dict(t=m["t"], me=False, text=m["text"]) for m in s.tg.msgs(since=REC0[0], chat=ALLOWED)]
    chat.sort(key=lambda m: m["t"])
    for m in chat:
        m["time"] = time.strftime("%H:%M:%S", time.localtime(m.pop("t")))
    cap = max((c for c in CAPS if c[0] <= t_rel), key=lambda c: c[0])
    speed = next((k for a, b, k in FF if a <= t_rel < b), 1)
    return dict(t=sim["t"], h=sim["h"], ao=sim["ao"], do=sim["do"], dist=tel.get("dist") or sim["dist"],
                level=tel.get("level"), pump=pv[26], fill=pv[13], net=netup[0],
                mode=st.get("mode"), state=st.get("state"), sprayLv=st.get("sprayLv"), alerts=st.get("alerts", []),
                serial=lines, chat=chat, speed=speed, end=t_rel >= END - 6,
                cap=dict(n=f"Cảnh {CAPS.index(cap) + 1}/8", t=cap[1], d=cap[2]))


pw = sync_playwright().start()
br = pw.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
frames = []
try:
    s.start_device(FW, net=dict(delay=120, jitter=60))
    s.dev.send("@fillrate 0.5"); s.dev.send("@sprayrate 0.03")
    s.wait(lambda: s.ctx("online") is True and s.ctx("telemetry"), 40)
    page = br.new_page(viewport={"width": 1920, "height": 1080})
    page.goto("file://" + os.path.join(HERE, "studio.html"))
    page.evaluate(f"document.getElementById('ifr').src='http://127.0.0.1:{s.nr}/dashboard/phunsuong'")
    page.frame_locator("#ifr").locator(".e2e .rtt-bars i").first.wait_for(timeout=60000)
    time.sleep(3)
    shots = [float(x) for x in PREVIEW.split(",")] if PREVIEW else None
    t0 = time.time(); REC0[0] = t0; ev = list(EVENTS); n = 0
    while True:
        t_rel = time.time() - t0
        if t_rel >= (max(shots) + 0.5 if shots else END):
            break
        while ev and ev[0][0] <= t_rel:
            _, fn = ev.pop(0)
            try:
                fn(page)
            except Exception as e:
                print("lỗi sự kiện", t_rel, e)
        page.evaluate("d => render(d)", snapshot(t_rel))
        if shots:
            if shots and t_rel >= shots[0]:
                page.screenshot(path=os.path.join(OUT, f"preview_{int(shots.pop(0))}.png"))
            time.sleep(0.25)
            continue
        f = os.path.join(FR, f"{n:05d}.jpg")
        page.screenshot(path=f, type="jpeg", quality=92)
        frames.append((t_rel, f, next((k for a, b, k in FF if a <= t_rel < b), 1))); n += 1
finally:
    br.close(); pw.stop(); s.close()

if not PREVIEW:
    lst = os.path.join(OUT, "frames.txt")
    with open(lst, "w") as fo:
        for i, (t, f, k) in enumerate(frames):
            nxt = frames[i + 1][0] if i + 1 < len(frames) else t + 0.25
            fo.write(f"file '{f}'\nduration {(nxt - t) / k:.4f}\n")
        fo.write(f"file '{frames[-1][1]}'\n")
    tmp = os.path.join(OUT, "video_tmp.mp4")
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst,
                        "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-crf", "20", "-preset", "veryfast",
                        "-movflags", "+faststart", tmp])
    if r.returncode == 0:
        os.replace(tmp, os.path.join(OUT, "demo_nhap_tuan9.mp4"))
    print("khung:", len(frames), "giây thật:", round(frames[-1][0], 1))
