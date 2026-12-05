"""Chạy hệ thống thử nghiệm lâu dài: broker + Node-RED (flow chỉ định) + Telegram giả + firmware V5.2 (PC).
Điều khiển qua HTTP 127.0.0.1:8099:
  /dev?l=@t 36        gửi 1 dòng tới firmware (cảm biến @t @h @ao @do @d, @wifi 0|1, lệnh Serial)
  /info               cổng Node-RED, broker
  /ctx?k=history      đọc flow context
  /crash  /boot       ESP32 mất điện / khởi động lại
"""
import json, os, sys, time, threading, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
sys.path.insert(0, os.path.expanduser("~/ws/phun-suong-vscode/test_tuan9/e2e"))
os.environ.setdefault("NR_DIR", "/home/claude/nr")
os.environ.setdefault("FORCE_DAY", "1")
import e2elib

flow_file = sys.argv[1]
FW = "/home/claude/fw_v52"
out = "/home/claude/stackout"
os.makedirs(out, exist_ok=True)
patch = json.loads(os.environ.get("CFG_PATCH", "[]"))
st = e2elib.Stack("dev", flow_file, FW, out, cfg_patch=[tuple(x) for x in patch] or None)
st.start_device(FW, steps=["@t 30", "@h 55", "@ao 3500", "@do 1", "@d 40", "@fillrate 0.6", "@sprayrate 0.25"])
print("NR", st.nr, "MQ", st.mq, flush=True)
json.dump({"nr": st.nr, "mq": st.mq, "tg": st.tg.port}, open("/home/claude/stack.json", "w"))


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _ok(self, obj):
        b = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = urllib.parse.parse_qs(u.query)
        if u.path == "/dev":
            for l in q.get("l", []):
                st.dev.send(l)
            return self._ok({"ok": True})
        if u.path == "/info":
            return self._ok({"nr": st.nr, "mq": st.mq})
        if u.path == "/ctx":
            return self._ok(st.ctx(q["k"][0]))
        if u.path == "/tg":
            return self._ok(st.tg.sent[-20:])
        if u.path == "/crash":
            st.pins_saved = getattr(st, "pins_saved", []) + st.dev.pins
            st.dev.crash(); return self._ok({"ok": True})
        if u.path == "/boot":
            st.start_device(FW, steps=[l for l in q.get("l", [])]); return self._ok({"ok": True})
        if u.path == "/tg_say":
            st.tg.say(q["text"][0]); return self._ok({"ok": True})
        if u.path == "/pins":
            return self._ok(st.dev.pins[-20:])
        if u.path == "/serial":
            return self._ok([l for _, l in st.dev.serial[-40:]])
        self._ok({"err": "?"})


srv = ThreadingHTTPServer(("127.0.0.1", 8099), H)
try:
    srv.serve_forever()
finally:
    st.close()
