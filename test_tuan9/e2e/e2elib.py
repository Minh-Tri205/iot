"""Môi trường kiểm thử E2E: broker aedes + Node-RED thật (flow Tuần 7) + Telegram API giả + firmware V5 thật
(chạy trên PC theo thời gian thật, nối broker qua paho-mqtt). Mỗi Stack dùng cổng riêng nên chạy song song được."""
import json, os, queue, re, shutil, socket, subprocess, threading, time, urllib.parse, urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import paho.mqtt.client as mqtt

NR_DIR = os.environ.get("NR_DIR", "/home/claude/nr")   # thư mục đã npm i node-red@4 @flowfuse/node-red-dashboard aedes@0.51
HERE = os.path.dirname(os.path.abspath(__file__))
BASE = "phunsuong07/nhom07/garden01"
TAB = "ps26000000000001"
ALLOWED = 111111111      # chat ID được phép (giả)
STRANGER = 999999999     # chat ID lạ


def free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def wait_port(port, t=30):
    end = time.time() + t
    while time.time() < end:
        try:
            socket.create_connection(("127.0.0.1", port), 0.5).close(); return True
        except OSError:
            time.sleep(0.2)
    raise RuntimeError(f"cổng {port} không mở")


# ---------------------------------------------------------------- Telegram giả
class FakeTelegram:
    def __init__(self):
        self.port = free_port()
        self.updates, self.sent, self.uid = [], [], 1000
        self.down_until = 0.0          # Tuần 8: giả lập Telegram API sập (trả 502)
        self.failed = []
        self.cv = threading.Condition()
        tg = self

        class H(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _json(self, obj):
                b = json.dumps(obj).encode()
                try:
                    self.send_response(200); self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
                except (BrokenPipeError, ConnectionResetError):   # Node-RED tắt giữa lúc long-polling
                    pass

            def _down(self):
                if time.time() < tg.down_until:
                    try:
                        self.send_response(502); self.send_header("Content-Length", "0"); self.end_headers()
                    except (BrokenPipeError, ConnectionResetError):
                        pass
                    return True
                return False

            def do_GET(self):
                if self._down():
                    return
                u = urllib.parse.urlparse(self.path); q = urllib.parse.parse_qs(u.query)
                if u.path.endswith("/getUpdates"):
                    off = int(q.get("offset", ["0"])[0]); to = min(int(q.get("timeout", ["0"])[0]), 3)
                    end = time.time() + to
                    with tg.cv:
                        while True:
                            res = [x for x in tg.updates if x["update_id"] >= off]
                            if res or time.time() >= end:
                                break
                            tg.cv.wait(0.2)
                    return self._json({"ok": True, "result": res})
                self._json({"ok": False})

            def do_POST(self):
                n = int(self.headers.get("Content-Length", 0)); body = json.loads(self.rfile.read(n) or b"{}")
                if time.time() < tg.down_until:
                    with tg.cv:
                        tg.failed.append({"t": time.time(), "chat_id": body.get("chat_id"), "text": body.get("text", "")})
                    self._down()
                    return
                if self.path.endswith("/sendMessage"):
                    with tg.cv:
                        tg.sent.append({"t": time.time(), "chat_id": body.get("chat_id"), "text": body.get("text", "")})
                    return self._json({"ok": True, "result": {"message_id": len(tg.sent)}})
                self._json({"ok": False})

        for _ in range(10):            # cổng vừa chọn có thể bị Stack khác chạy song song giành mất -> chọn lại
            try:
                self.srv = ThreadingHTTPServer(("127.0.0.1", self.port), H)
                break
            except OSError:
                self.port = free_port()
        else:
            raise RuntimeError("không mở được cổng cho Telegram giả")
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def say(self, text, chat=ALLOWED, user="ban_test"):
        with self.cv:
            self.uid += 1
            self.updates.append({"update_id": self.uid, "message": {
                "message_id": self.uid, "date": int(time.time()), "text": text,
                "chat": {"id": chat, "type": "private"}, "from": {"id": chat, "username": user, "first_name": user}}})
            self.cv.notify_all()

    def msgs(self, since=0, chat=None, contains=None):
        with self.cv:
            return [m for m in self.sent if m["t"] >= since and (chat is None or str(m["chat_id"]) == str(chat))
                    and (contains is None or contains in m["text"])]

    def close(self):
        self.srv.shutdown()


# ---------------------------------------------------------------- ESP32 (firmware chạy trên PC) + mạng giả lập
class Device:
    """Cầu nối firmware <-> broker. net: giả lập đường Internet giữa ESP32 (Wokwi) và broker công cộng
    delay/jitter (ms, mỗi chiều), drop_tel (xác suất mất telemetry), drop_cmd (chặn lệnh xuống),
    dup_cmd (broker giao lệnh 2 lần), cmd_delay (ms, thêm cho lệnh xuống)."""

    def __init__(self, fw, port, logf, net=None):
        import heapq, random
        self.heapq, self.random = heapq, random
        self.port, self.log = port, open(logf, "a", encoding="utf-8")
        self.net = dict(delay=0, jitter=0, drop_tel=0.0, drop_cmd=False, dup_cmd=False, cmd_delay=0)
        if net:
            self.net.update(net)
        self.p = subprocess.Popen([fw, "--realtime"], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  text=True, bufsize=1)
        self.cli = None
        self.closing = False
        self.lock = threading.Lock()
        self.serial, self.pins, self.pubs, self.cmds_in = [], [], [], []
        self.dropped = {"tel": 0, "cmd": 0}
        self.heap, self.hcv, self.seqn = [], threading.Condition(), 0
        self.last_up = self.last_down = 0.0
        self.t0 = time.time()
        threading.Thread(target=self._reader, daemon=True).start()
        threading.Thread(target=self._sched, daemon=True).start()

    # --- bộ lập lịch: giao bản tin sau độ trễ, giữ thứ tự từng chiều như TCP ---
    def _lat(self):
        n = self.net
        return max(0.0, (n["delay"] + self.random.uniform(-n["jitter"], n["jitter"])) / 1000.0)

    def _at(self, when, fn):
        with self.hcv:
            self.seqn += 1
            self.heapq.heappush(self.heap, (when, self.seqn, fn))
            self.hcv.notify()

    def _sched(self):
        while True:
            with self.hcv:
                while not self.heap or self.heap[0][0] > time.time():
                    self.hcv.wait(0.01 if self.heap else 0.2)
                _, _, fn = self.heapq.heappop(self.heap)
            try:
                fn()
            except Exception as e:
                try:
                    self.log.write(f"[bridge] lỗi: {e!r}\n")
                except ValueError:
                    pass

    def _mk_client(self, cid, wt, wr, wm):
        c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=cid)
        c.will_set(wt, wm, qos=1, retain=bool(int(wr)))
        c.on_message = self._on_cmd
        c.on_disconnect = self._on_disc
        try:
            c.connect("127.0.0.1", self.port, keepalive=15)
        except OSError:
            self.send("@mqttlost")      # broker không chạy: firmware sẽ tự thử lại
            return None
        c.loop_start()
        for _ in range(100):           # chờ CONNACK: paho bỏ bản tin QoS 0 gửi trước khi kết nối xong
            if c.is_connected():
                break
            time.sleep(0.05)
        return c

    def _on_disc(self, cl, u, flags, rc, props=None):
        if self.closing or cl is not self.cli:
            return
        self.cli = None
        threading.Thread(target=lambda: (cl.loop_stop()), daemon=True).start()
        self.send("@mqttlost")

    def _on_cmd(self, cl, u, m):
        line = "@mqtt " + m.payload.decode()
        with self.lock:
            self.cmds_in.append((time.time(), m.payload.decode()))
        if self.net["drop_cmd"]:
            self.dropped["cmd"] += 1
            self.log.write(f"{time.strftime('%H:%M:%S')} [mạng giả lập] CHẶN lệnh: {m.payload.decode()}\n")
            return
        when = max(self.last_down, time.time() + self._lat() + self.net["cmd_delay"] / 1000.0)
        self.last_down = when
        self._at(when, lambda: self.send(line))
        if self.net["dup_cmd"]:
            self._at(when + 0.3, lambda: self.send(line))

    def _reader(self):
        for line in self.p.stdout:
            line = line.rstrip("\n")
            now = time.time()
            self.log.write(f"{time.strftime('%H:%M:%S')} {line}\n"); self.log.flush()
            if line.startswith("@@CONNECT "):
                cid, wt, wr, wm = line[10:].split("\t")
                if self.cli:
                    old = self.cli; self.cli = None
                    threading.Thread(target=old.loop_stop, daemon=True).start()
                self.cli = self._mk_client(cid, wt, wr, wm)
            elif line.startswith("@@SUB "):
                topic = line[6:]
                if self.cli:
                    self.cli.subscribe(topic, qos=1)
            elif line.startswith("@@PUB "):
                _, r, topic, payload = line[6:].split("\t", 3)
                with self.lock:
                    self.pubs.append((now, topic, payload))
                if topic.endswith("/telemetry") and self.random.random() < self.net["drop_tel"]:
                    self.dropped["tel"] += 1
                    continue
                cli = self.cli
                when = max(self.last_up, now + self._lat())
                self.last_up = when
                self._at(when, lambda c=cli, t=topic, pl=payload, rr=(r == "1"): c and c.is_connected() and c.publish(t, pl, qos=0, retain=rr))
            elif line.startswith("@@PIN "):
                _, pin, val, _t = line.split(" ")
                with self.lock:
                    self.pins.append((now, int(pin), int(val)))
            elif line.startswith("@@DROP"):
                if self.cli:   # ngắt đột ngột (không DISCONNECT) -> broker gửi Last Will
                    cl = self.cli; self.cli = None
                    cl.loop_stop()
                    try:
                        cl.socket().close()
                    except Exception:
                        pass
            else:
                with self.lock:
                    self.serial.append((now, line))

    def send(self, line):
        try:
            self.log.write(f"{time.strftime('%H:%M:%S')} >>> {line}\n"); self.log.flush()
        except ValueError:      # đã đóng (thiết bị tắt) – bỏ qua bản tin đến muộn
            return
        try:
            self.p.stdin.write(line + "\n"); self.p.stdin.flush()
        except (BrokenPipeError, ValueError):
            pass

    def pin_after(self, t0, pin, val, timeout=15):
        end = time.time() + timeout
        while time.time() < end:
            with self.lock:
                for t, p, v in self.pins:
                    if t >= t0 and p == pin and v == val:
                        return t
            time.sleep(0.02)
        return None

    def crash(self):
        """Mất điện / khởi động lại đột ngột: không DISCONNECT, broker gửi Last Will."""
        self.closing = True
        if self.cli:
            cl = self.cli; self.cli = None
            cl.loop_stop()
            try:
                cl.socket().close()
            except Exception:
                pass
        self.p.kill()
        self.log.close()

    def close(self):
        self.closing = True
        try:
            self.send("@quit"); self.p.wait(3)
        except Exception:
            self.p.kill()
        if self.cli:
            self.cli.loop_stop(); self.cli.disconnect()
        try:
            self.log.close()
        except Exception:
            pass


# ---------------------------------------------------------------- Stack đầy đủ
class Stack:
    def __init__(self, name, flow_file, fw, outdir, cfg_patch=None):
        self.name, self.out = name, os.path.join(outdir, name)
        shutil.rmtree(self.out, ignore_errors=True); os.makedirs(self.out)
        self.mq, self.nr = free_port(), free_port()
        self.broker = subprocess.Popen(["node", os.path.join(HERE, "broker.js"), str(self.mq)],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        wait_port(self.mq)
        self.tg = FakeTelegram()
        if os.environ.get("FORCE_DAY"):   # hồi quy: lịch R5 mở 0–24 h để kết quả không phụ thuộc giờ chạy
            cfg_patch = list(cfg_patch or []) + [("scheduleStartHour: 8,", "scheduleStartHour: 0,"), ("scheduleEndHour: 18,", "scheduleEndHour: 24,")]
        flow = json.load(open(flow_file, encoding="utf-8"))
        for n in flow:
            if n["type"] == "mqtt-broker":
                n["broker"], n["port"] = "127.0.0.1", str(self.mq)
            if n.get("name") == "Cấu hình" and cfg_patch:
                key = "initialize" if "scheduleStartHour" in (n.get("initialize") or "") else "func"   # tuần 8: cấu hình ở On Start
                for a, b in cfg_patch:
                    assert a in n[key], a
                    n[key] = n[key].replace(a, b)
        ud = os.path.join(self.out, "nr"); os.makedirs(ud)
        json.dump(flow, open(os.path.join(ud, "flows.json"), "w"), ensure_ascii=False)
        os.makedirs(os.path.join(self.out, "log"))
        env = dict(os.environ, TELEGRAM_BOT_TOKEN="123:TEST", TELEGRAM_API_BASE=f"http://127.0.0.1:{self.tg.port}",
                   TELEGRAM_ALLOWED_IDS=str(ALLOWED), PHUNSUONG_LOG_DIR=os.path.join(self.out, "log"),
                   TZ="Asia/Ho_Chi_Minh", NODE_PATH=os.path.join(NR_DIR, "node_modules"))
        # palette Dashboard 2.0 phải nằm trong userDir/node_modules
        os.symlink(os.path.join(NR_DIR, "node_modules"), os.path.join(ud, "node_modules"))
        with open(os.path.join(ud, "package.json"), "w") as f:
            json.dump({"name": "nrtest", "dependencies": {"@flowfuse/node-red-dashboard": "*"}}, f)
        self.env, self.ud = env, ud
        self.nrlog = open(os.path.join(self.out, "node-red.log"), "a")
        self.hist_saved = []
        self.dev = None
        self.devn = 0
        self._start_nr()
        self.t0 = time.time()

    def _start_nr(self):
        self.node = subprocess.Popen(["node", os.path.join(NR_DIR, "node_modules/node-red/red.js"), "-u", self.ud,
                                      "-p", str(self.nr), "-s", os.path.join(HERE, "settings.js")],
                                     stdout=self.nrlog, stderr=subprocess.STDOUT, env=self.env)
        wait_port(self.nr, 60)
        self.wait_ctx("cfg", 30)

    def restart_nodered(self):
        """Tắt Node-RED (như tắt cửa sổ Ctrl+C) rồi chạy lại: bộ nhớ flow mất, flows.json và file log còn."""
        self.hist_saved += self.ctx("history") or []
        self.node.terminate()
        try:
            self.node.wait(10)
        except Exception:
            self.node.kill()
        time.sleep(1)
        self.nrlog.write(f"\n===== {time.strftime('%H:%M:%S')} KHỞI ĐỘNG LẠI NODE-RED =====\n"); self.nrlog.flush()
        self._start_nr()

    def stop_broker(self):
        self.broker.kill(); self.broker.wait()

    def start_broker(self):
        self.broker = subprocess.Popen(["node", os.path.join(HERE, "broker.js"), str(self.mq)],
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        wait_port(self.mq)

    def reboot_device(self, fw, wait_down=1.0, steps=()):
        """ESP32 mất điện rồi chạy lại: không DISCONNECT -> Last Will; firmware khởi động từ đầu (AUTO)."""
        net = self.dev.net
        self.pins_saved = getattr(self, "pins_saved", []) + self.dev.pins
        self.dev.crash()
        time.sleep(wait_down)
        self.start_device(fw, steps, net)

    # --- Node-RED admin API ---
    def api(self, path, data=None):
        req = urllib.request.Request(f"http://127.0.0.1:{self.nr}{path}", method="POST" if data is not None else "GET",
                                     data=json.dumps(data).encode() if data is not None else None,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=10) as r:
            b = r.read()
            try:
                return json.loads(b)
            except ValueError:
                return b.decode()

    def ctx(self, key):
        try:
            r = self.api(f"/context/flow/{TAB}/{key}")
        except Exception:
            return None
        v = r.get("memory", r) if isinstance(r, dict) else r
        if isinstance(v, dict) and "msg" in v:
            fmt = v.get("format", "")
            if fmt == "undefined" or fmt == "null":
                return None
            if fmt.startswith("string"):
                return v["msg"]
            try:
                return json.loads(v["msg"])
            except ValueError:
                return v["msg"]
        return v

    def wait_ctx(self, key, t=20):
        end = time.time() + t
        while time.time() < end:
            if self.ctx(key) not in (None, "undefined"):
                return True
            time.sleep(0.5)
        raise RuntimeError(f"không có flow.{key}")

    def inject(self, node_id):
        self.api(f"/inject/{node_id}", {})

    def history(self):
        return self.api("/phunsuong/stats") and self.ctx("history") or []

    def stats(self):
        return self.api("/phunsuong/stats")

    def logs(self, code=None, typ=None, since=None):
        h = self.hist_saved + (self.ctx("history") or [])
        return [e for e in h if (code is None or e.get("code") == code) and (typ is None or e.get("type") == typ)
                and (since is None or e.get("time", "") >= since)]

    def start_device(self, fw, steps=(), net=None):
        self.devn += 1
        self.dev = Device(fw, self.mq, os.path.join(self.out, "esp32-serial.log"), net)
        if self.devn > 1:
            self.dev.log.write(f"\n===== {time.strftime('%H:%M:%S')} ESP32 KHỞI ĐỘNG LẠI (lần {self.devn - 1}) =====\n")
        self.dev.send("log0")
        for s in steps:
            self.dev.send(s)

    def wait(self, cond, t, every=0.5):
        end = time.time() + t
        while time.time() < end:
            v = cond()
            if v:
                return v
            time.sleep(every)
        return cond()

    def now_str(self):
        return time.strftime("%Y-%m-%d %H:%M:%S")

    def close(self):
        # lưu bằng chứng: nhật ký Node-RED, tin Telegram
        try:
            json.dump(self.hist_saved + (self.ctx("history") or []), open(os.path.join(self.out, "nodered-history.json"), "w"),
                      ensure_ascii=False, indent=1)
            json.dump(self.ctx("e2e"), open(os.path.join(self.out, "e2e-health.json"), "w"), ensure_ascii=False, indent=1)
        except Exception:
            pass
        with open(os.path.join(self.out, "telegram.txt"), "w", encoding="utf-8") as f:
            for m in self.tg.sent:
                f.write(f"--- {time.strftime('%H:%M:%S', time.localtime(m['t']))} → chat {m['chat_id']}\n{m['text']}\n\n")
        if self.dev:
            self.dev.close()
        self.node.terminate(); self.broker.terminate(); self.tg.close()
        if self.dev:
            with open(os.path.join(self.out, "relay-pins.txt"), "w") as f:
                for t, pin, v in getattr(self, "pins_saved", []) + self.dev.pins:
                    f.write(f"{time.strftime('%H:%M:%S', time.localtime(t))}.{int(t % 1 * 1000):03d} GPIO{pin} {'BẬT' if v else 'TẮT'}\n")
        try:
            self.node.wait(5)
        except Exception:
            self.node.kill()
        self.nrlog.close()
