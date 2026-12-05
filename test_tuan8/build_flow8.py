#!/usr/bin/env python3
"""Dựng flow Node-RED Tuần 8 (tích hợp đầu-cuối) từ flow Tuần 7.
Dùng: python3 build_flow8.py <flow tuần 7> <flow tuần 8 đầu ra>"""
import json, sys

SRC, DST = sys.argv[1], sys.argv[2]
flow = json.load(open(SRC, encoding="utf-8"))
by_name = {n.get("name"): n for n in flow if n.get("name")}
by_id = {n["id"]: n for n in flow}
Z = "ps26000000000001"
LOG = "ps2600000000001e"      # Ghi nhật ký
SEND = "ps2600000000001b"     # Gửi lệnh xuống thiết bị
TGSEND = "ps26000000000034"   # Telegram: sendMessage


def node(name):
    return by_name[name]


def rep(n, old, new, cnt=1):
    f = n["func"]
    assert f.count(old) == cnt, (n["name"], old[:90], f.count(old))
    n["func"] = f.replace(old, new)


def fn(id_, name, x, y, outputs, wires, func, libs=None):
    return {"id": id_, "type": "function", "z": Z, "name": name, "func": func, "outputs": outputs, "timeout": 0,
            "noerr": 0, "initialize": "", "finalize": "", "libs": libs or [], "x": x, "y": y, "wires": wires}


def inj(id_, name, x, y, wires, repeat="", once=False, delay=0.1, payload="", ptype="date"):
    return {"id": id_, "type": "inject", "z": Z, "name": name, "props": [{"p": "payload"}], "repeat": repeat,
            "crontab": "", "once": once, "onceDelay": delay, "topic": "", "payload": payload, "payloadType": ptype,
            "x": x, "y": y, "wires": wires}


# ------------------------------------------------------------------ tab
tab = by_id[Z]
tab["label"] = "Phun sương – Tuần 8 (Tích hợp đầu-cuối)"
tab["info"] = ("Đề tài 26 – Dàn phun sương (firmware V5.1). Tuần 8: chặn lệnh khi thiết bị offline, báo lệnh quá hạn, "
               "đếm bản tin mất theo seq, phát hiện ESP32 khởi động lại và đồng bộ lại luật, ping đo khứ hồi, "
               "gửi lại tin Telegram khi lỗi mạng, lưu bộ đếm trong ngày qua lần khởi động lại Node-RED. "
               "Sức khỏe đầu-cuối: Dashboard (thẻ Kết nối đầu-cuối), /phunsuong/e2e, Telegram /ketnoi.")

# ------------------------------------------------------------------ Cấu hình: thông số + khôi phục bộ đếm ngày
cfgn = node("Cấu hình")
rep(cfgn, """    remindMax: 3,             // R13: nhắc tối đa 3 lần""", """    remindMax: 3,             // R13: nhắc tối đa 3 lần
    // ---- TUẦN 8: tích hợp đầu-cuối ----
    cmdTimeoutS: 10,          // lệnh gửi xuống quá 10 s chưa có cmd/ack -> báo "không phản hồi"
    pingS: 30,                // mỗi 30 s gửi {"cmd":"ping"} đo độ trễ khứ hồi Node-RED -> ESP32 -> Node-RED
    stateFile: logDir + "/phunsuong-state.json",       // lưu bộ đếm trong ngày (R6, R12) mỗi 5 s, đọc lại khi khởi động""")
rep(cfgn, """// Token bot KHÔNG để trong flow: đặt biến môi trường TELEGRAM_BOT_TOKEN (xem hướng dẫn)""",
    """// Tuần 8: Node-RED khởi động lại giữa ngày thì đọc lại bộ đếm đã lưu (nếu cùng ngày),
// tránh hạn mức phun R6 bị đếm lại từ 0 và báo cáo R12 thiếu số liệu
let restored = null;
try {
    const today = new Date().toLocaleDateString("sv-SE");
    if (fs.existsSync(cfg.stateFile)) {
        const s = JSON.parse(fs.readFileSync(cfg.stateFile, "utf8"));
        if (s.day === today) {
            if (s.daily) flow.set("daily", Object.assign({}, s.daily, { sprayStart: null }));
            // lúc lưu bơm đang chạy: nếu ESP32 vẫn còn phun thì đếm tiếp từ mốc đã lưu (không mất thời gian Node-RED tắt)
            flow.set("restoreSprayingAt", s.sprayingAt || null);
            if (s.dayStats) flow.set("dayStats", s.dayStats);
            if (s.dayAlerts) flow.set("dayAlerts", s.dayAlerts);
            restored = s;
        }
    }
} catch (e) { node.warn("Không đọc được " + cfg.stateFile + ": " + e.message); }
// Token bot KHÔNG để trong flow: đặt biến môi trường TELEGRAM_BOT_TOKEN (xem hướng dẫn)""")
rep(cfgn, """node.status({ fill: hasToken ? "green" : "yellow", shape: "dot",
    text: cfg.base + (hasToken ? " · Telegram OK" : " · chưa có token Telegram") });
return null;""", """node.status({ fill: hasToken ? "green" : "yellow", shape: "dot",
    text: cfg.base + (hasToken ? " · Telegram OK" : " · chưa có token Telegram") + (restored ? " · đã khôi phục bộ đếm" : "") });
if (!restored) return null;
const d = restored.daily || {};
return { payload: { type: "RULE", code: "STATE_RESTORE", level: "info", source: "node-red",
    msg: `Node-RED khởi động lại: khôi phục bộ đếm hôm nay (đã phun ${Math.round(d.spraySec || 0)} s, ${d.cycles || 0} đợt` +
        (d.limitHit ? ", đã chạm hạn mức" : "") + `, lưu lúc ${restored.savedAt})` } };""")
# Tuần 8: chuyển toàn bộ cấu hình sang tab "On Start" (initialize) – chạy ngay khi Deploy/khởi động, TRƯỚC mọi bản tin MQTT.
# Tuần 5–7 chạy bằng inject "Khởi động" sau 0,5 s: các bản tin retained (status online, state, config) tới sớm hơn
# bị node "Phân loại bản tin" bỏ qua vì chưa có cfg -> Node-RED khởi động lại thì không biết ESP32 đang online.
init = cfgn["func"]
init = init.replace("""node.status({ fill: hasToken ? "green" : "yellow", shape: "dot",
    text: cfg.base + (hasToken ? " · Telegram OK" : " · chưa có token Telegram") + (restored ? " · đã khôi phục bộ đếm" : "") });
if (!restored) return null;
const d = restored.daily || {};
return { payload: { type: "RULE", code: "STATE_RESTORE", level: "info", source: "node-red",
    msg: `Node-RED khởi động lại: khôi phục bộ đếm hôm nay (đã phun ${Math.round(d.spraySec || 0)} s, ${d.cycles || 0} đợt` +
        (d.limitHit ? ", đã chạm hạn mức" : "") + `, lưu lúc ${restored.savedAt})` } };""",
"""node.status({ fill: hasToken ? "green" : "yellow", shape: "dot",
    text: cfg.base + (hasToken ? " · Telegram OK" : " · chưa có token Telegram") + (restored ? " · đã khôi phục bộ đếm" : "") });
const d = (restored && restored.daily) || {};
flow.set("restoreLog", restored ? `Node-RED khởi động lại: khôi phục bộ đếm hôm nay (đã phun ${Math.round(d.spraySec || 0)} s, ${d.cycles || 0} đợt` +
    (d.limitHit ? ", đã chạm hạn mức" : "") + `, lưu lúc ${restored.savedAt})` : null);""")
assert "flow.set(\"restoreLog\"" in init or 'flow.set("restoreLog"' in init
init = init.replace("// ====== CẤU HÌNH – SỬA Ở ĐÂY ======",
    "// ====== CẤU HÌNH – SỬA Ở ĐÂY (tab On Start: chạy ngay khi Deploy, trước mọi bản tin MQTT) ======\n"
    "// Sửa xong bấm Done → Deploy. Tab On Message chỉ ghi nhật ký khôi phục bộ đếm.")
cfgn["initialize"] = init
cfgn["func"] = r"""// Cấu hình nằm ở tab "On Start" (mở node → tab On Start). Tab này chạy khi Deploy, trước mọi bản tin MQTT.
// Ở đây chỉ ghi nhật ký nếu vừa khôi phục bộ đếm trong ngày (inject "Khởi động" kích hoạt 0,5 s sau Deploy).
const text = flow.get("restoreLog");
if (!text) return null;
flow.set("restoreLog", null);
return { payload: { type: "RULE", code: "STATE_RESTORE", level: "info", source: "node-red", msg: text } };"""
cfgn["libs"] = [{"var": "fs", "module": "fs"}]
cfgn["outputs"] = 1
cfgn["wires"] = [[LOG]]

# ------------------------------------------------------------------ Gửi lệnh: chặn khi offline, ping, thống kê
send = node("Gửi lệnh xuống thiết bị")
send["func"] = r'''// Gửi lệnh xuống thiết bị: gắn id để ghép với ack, ghi log
// Tuần 8: chặn lệnh khi ESP32 offline (báo ngay cho người bấm), lệnh ping đo khứ hồi, thống kê lệnh
const cfg = flow.get("cfg");
if (!cfg) return null;
const now = Date.now();
const source = msg.source || "manual";
const id = `nr-${source}-${now}-${Math.floor(Math.random() * 1000)}`;
const payload = Object.assign({}, msg.payload, { id });
const isPing = payload.cmd === "ping";
const val = payload.value === undefined ? "" : payload.value;
const stats = flow.get("cmdStats") || { sent: 0, ok: 0, rejected: 0, timeout: 0, blocked: 0, late: 0 };

// ESP32 offline (Last Will) -> không gửi: broker không giữ lệnh cho thiết bị dùng clean session,
// gửi đi sẽ mất mà người bấm chỉ thấy "đang chờ" mãi
if (flow.get("online") !== true) {
    if (isPing) return null;
    stats.blocked++; flow.set("cmdStats", stats);
    const text = `ESP32 đang offline – lệnh ${payload.cmd}${val === "" ? "" : "=" + val} KHÔNG được gửi. Kiểm tra Wokwi / Wi-Fi rồi thử lại.`;
    if (source === "dashboard") flow.set("lastAck", { at: now, ok: false, title: "Không gửi được lệnh", cmd: payload.cmd, value: val, msg: text, source });
    return [null,
        { payload: { type: "CMD_BLOCKED", code: `${payload.cmd}=${val}`, level: "warning", source, msg: text } },
        msg.chatId ? { chatId: msg.chatId, text: "🔌 " + text } : null];
}

// Tuần 7 – R11: ngoài giờ (R5) hoặc đã hết hạn mức (R6) thì lệnh tay kèm hold:true
// để ESP32 giữ MANUAL, không tự về AUTO rồi phun lại ngoài ý muốn
const dly = flow.get("daily") || {};
const holdNeeded = flow.get("phase") === "night" || (dly.day === new Date().toLocaleDateString("sv-SE") && !!dly.limitHit);
const manualCmd = ["spray", "fill", "pump"].includes(payload.cmd) || (payload.cmd === "mode" && payload.value === "manual");
if (holdNeeded && manualCmd && payload.hold === undefined) payload.hold = true;
// người dùng chủ động bật AUTO -> SYNC tôn trọng trong 30 phút (không ép lại MANUAL ban đêm)
if ((source === "dashboard" || source === "telegram") && payload.cmd === "mode") flow.set("userModeAt", { at: now, value: payload.value });

const pending = flow.get("pending") || {};
pending[id] = { ts: now, source, chatId: msg.chatId, cmd: payload.cmd, value: val };
for (const k of Object.keys(pending)) if (now - pending[k].ts > 300000) delete pending[k];   // dọn rác (bình thường node "Lệnh quá hạn" đã xử lý)
flow.set("pending", pending);
const out = { topic: `${cfg.base}/cmd`, payload: JSON.stringify(payload), qos: 1, retain: false };
if (isPing) return [out, null, null];   // ping không ghi nhật ký
stats.sent++; flow.set("cmdStats", stats);
return [
    out,
    { payload: { type: "CMD", code: `${payload.cmd}=${val}`,
      level: "info", source, msg: `Gửi lệnh ${payload.cmd}${val === "" ? "" : "=" + val}` +
        (payload.hold ? " (giữ MANUAL)" : "") + (msg.chatId ? ` (Telegram chat ${msg.chatId})` : "") } },
    null
];'''
send["outputs"] = 3
send["wires"] = [send["wires"][0], [LOG], [TGSEND]]

# ------------------------------------------------------------------ Ack: ping, phản hồi trễ, thống kê
ack = node("Ack + đo độ trễ")
ack["func"] = r'''// Kết quả lệnh: ghép với lệnh đã gửi (theo id) để đo độ trễ
// Tuần 8: ack của ping -> thống kê khứ hồi (không ghi nhật ký); ack đến sau khi đã báo quá hạn -> "phản hồi trễ"
const a = msg.payload || {};
const pending = flow.get("pending") || {};
const timedOut = flow.get("timedOut") || {};
const stats = flow.get("cmdStats") || { sent: 0, ok: 0, rejected: 0, timeout: 0, blocked: 0, late: 0 };
const now = Date.now();
if (a.cmd === "ping") {
    const ps = flow.get("pingStats") || { sent: 0, ok: 0, lost: 0, late: 0 };
    if (a.id && pending[a.id]) {
        const ms = now - pending[a.id].ts;
        delete pending[a.id]; flow.set("pending", pending);
        const rtt = flow.get("rtt") || [];
        rtt.push({ t: now, ms }); while (rtt.length > 120) rtt.shift();
        flow.set("rtt", rtt);
        ps.ok++;
    } else if (a.id && timedOut[a.id]) { ps.late++; delete timedOut[a.id]; flow.set("timedOut", timedOut); }
    flow.set("pingStats", ps);
    return [null, null];
}
let latency = null, source = "khác", chatId = null, late = false;
if (a.id && pending[a.id]) {
    latency = now - pending[a.id].ts;
    source = pending[a.id].source;
    chatId = pending[a.id].chatId;
    delete pending[a.id];
    flow.set("pending", pending);
    const lat = flow.get("latency") || [];
    lat.push(latency);
    while (lat.length > 50) lat.shift();
    flow.set("latency", lat);
    if (a.ok) stats.ok++; else stats.rejected++;
} else if (a.id && timedOut[a.id]) {
    // đã báo "không phản hồi" rồi mà ack mới tới (mạng chậm / thiết bị vừa kết nối lại)
    late = true;
    latency = now - timedOut[a.id].ts;
    source = timedOut[a.id].source;
    chatId = timedOut[a.id].chatId;
    delete timedOut[a.id];
    flow.set("timedOut", timedOut);
    stats.late++;
}
flow.set("cmdStats", stats);
const val = (a.value === undefined || a.value === null) ? "" : a.value;
// Kết quả cho Dashboard (hiện thông báo) – chỉ lệnh do người dùng gửi
if (source === "dashboard" || source === "telegram") {
    flow.set("lastAck", { at: now, ok: !!a.ok, cmd: a.cmd, value: val, msg: a.msg, source, latencyMs: latency,
        title: late ? (a.ok ? "ESP32 đã thực hiện (phản hồi trễ)" : "ESP32 từ chối (phản hồi trễ)") : undefined });
}
const log = { payload: { type: "ACK", code: `${a.cmd}=${val}`, level: a.ok ? "info" : "warning", source,
    msg: (late ? "PHẢN HỒI TRỄ – " : "") + `${a.ok ? "OK" : "TỪ CHỐI"}: ${a.msg}` + (latency !== null ? ` (độ trễ ${latency} ms)` : ""),
    latencyMs: latency } };
// Lệnh đến từ Telegram -> trả lời đúng chat đã gửi
const reply = chatId ? { chatId, text: (late ? "ℹ️ Phản hồi trễ – " : "") + (a.ok ? "✅ ESP32 đã thực hiện: " : "⛔ ESP32 từ chối: ") + a.msg +
    (latency !== null ? ` <i>(${latency} ms)</i>` : "") } : null;
return [log, reply];'''

# ------------------------------------------------------------------ Online/offline: thêm đầu ra đồng bộ khi online lại
onl = node("Online / offline")
rep(onl, """flow.set("online", !off);
return { payload: { type: off ? "ALERT" : "ALERT_CLEAR", code: "DEVICE_OFFLINE",
    level: off ? "critical" : "info", source: "device",
    msg: off ? "Thiết bị offline (Last Will từ broker)" : "Thiết bị online" } };""",
    """flow.set("online", !off);
return [{ payload: { type: off ? "ALERT" : "ALERT_CLEAR", code: "DEVICE_OFFLINE",
    level: off ? "critical" : "info", source: "device",
    msg: off ? "Thiết bị offline (Last Will từ broker)" : "Thiết bị online" } },
    off ? null : { why: "thiết bị vừa online lại" }];   // Tuần 8: online lại -> đồng bộ luật (SYNC)""")
onl["outputs"] = 2
onl["wires"] = [[LOG], ["ps26000000000086"]]

# ------------------------------------------------------------------ Telegram: sendMessage mang theo text để gửi lại
tgs = node("Telegram: sendMessage")
rep(tgs, """    chatId: msg.chatId };""", """    chatId: msg.chatId, text: msg.text, attempt: msg.attempt || 1 };   // Tuần 8: giữ text để gửi lại khi lỗi""")
tgr = node("Telegram: kết quả gửi")
tgr["func"] = r'''// Kiểm tra kết quả gửi tin. Tuần 8: lỗi mạng / 5xx / 429 thì gửi lại tối đa 3 lần (5 s, 10 s hoặc theo retry_after)
const ok = msg.statusCode === 200 && msg.payload && msg.payload.ok;
const tg = flow.get("tgHealth") || { sendOkAt: 0, fails: 0, retries: 0, pollAt: 0 };
if (ok) {
    tg.sendOkAt = Date.now(); flow.set("tgHealth", tg);
    node.status({ fill: "green", shape: "dot", text: `đã gửi tới ${msg.chatId}` + (msg.attempt > 1 ? ` (lần ${msg.attempt})` : "") });
    return [null, null];
}
const code = msg.statusCode;
const att = msg.attempt || 1;
const retryable = !code || typeof code === "string" || code >= 500 || code === 429;   // 4xx khác: sai chat ID/định dạng -> không gửi lại
if (retryable && att < 3) {
    tg.retries++; flow.set("tgHealth", tg);
    const after = (msg.payload && msg.payload.parameters && msg.payload.parameters.retry_after) || 0;
    const wait = code === 429 ? Math.max(1, after) * 1000 : 5000 * att;
    node.status({ fill: "yellow", shape: "ring", text: `lỗi ${code || "mạng"} – gửi lại sau ${wait / 1000} s (lần ${att + 1})` });
    return [{ chatId: msg.chatId, text: msg.text, attempt: att + 1, delay: wait }, null];
}
tg.fails++; flow.set("tgHealth", tg);
node.status({ fill: "red", shape: "dot", text: `lỗi gửi ${code}` });
node.warn("Telegram sendMessage lỗi: " + JSON.stringify(msg.payload).slice(0, 200));
return [null, { payload: { type: "NET", code: "TG_SEND_FAIL", level: "warning", source: "telegram",
    msg: `Gửi Telegram tới chat ${msg.chatId} thất bại sau ${att} lần (mã ${code || "lỗi mạng"})` } }];'''
tgr["outputs"] = 2
tgr["wires"] = [["ps2600000000008a"], [LOG]]

# ------------------------------------------------------------------ Telegram: ghi nhận lần hỏi thành công + /ketnoi
tgc = node("Telegram: kiểm tra chat ID + đổi lệnh")
rep(tgc, """const cmds = [], replies = [], logs = [], reports = [];""",
    """const tgh = flow.get("tgHealth") || { sendOkAt: 0, fails: 0, retries: 0, pollAt: 0 };
tgh.pollAt = Date.now(); flow.set("tgHealth", tgh);   // Tuần 8: sức khỏe kênh Telegram
const cmds = [], replies = [], logs = [], reports = [];""")
rep(tgc, """    "/baocao – báo cáo hôm nay (phun, nhiệt độ, cảnh báo)\\n" +""",
    """    "/baocao – báo cáo hôm nay (phun, nhiệt độ, cảnh báo)\\n" +
    "/ketnoi – sức khỏe kết nối ESP32 ↔ broker ↔ Node-RED\\n" +""")
rep(tgc, """    if (cmd === "/baocao") { reports.push({ kind: "report", chatId }); continue; }""",
    """    if (cmd === "/baocao") { reports.push({ kind: "report", chatId }); continue; }
    if (cmd === "/ketnoi") {   // Tuần 8: sức khỏe đầu-cuối
        const e = flow.get("e2e") || {};
        const L = e.link || {}, R = e.rtt || {}, C = e.cmd || {};
        const icon = { ok: "🟢", warn: "🟡", bad: "🔴" }[e.verdict] || "⚪";
        replies.push({ chatId, text: `<b>${icon} Kết nối đầu-cuối</b>\\n` +
            `ESP32: ${e.online ? "online" : "OFFLINE"} · dữ liệu cách đây ${e.telAgeS ?? "—"} s · khởi động lại ${L.reboots || 0} lần\\n` +
            `Bản tin nhận ${L.rx || 0}, mất ${L.lost || 0} (${L.lossPct ?? 0} %)\\n` +
            `Khứ hồi (ping): TB ${R.avg ?? "—"} ms · p95 ${R.p95 ?? "—"} ms · mất ${R.lost || 0}/${R.sent || 0}\\n` +
            `Lệnh: gửi ${C.sent || 0} · thực hiện ${C.ok || 0} · từ chối ${C.rejected || 0} · quá hạn ${C.timeout || 0} · chặn (offline) ${C.blocked || 0}` +
            ((e.reasons || []).length ? "\\n⚠️ " + e.reasons.map(esc).join("\\n⚠️ ") : "") });
        continue;
    }""")

# ------------------------------------------------------------------ State + R6: đếm tiếp phần đang phun sau khi khôi phục
st6 = node("State + R6 hạn mức phun")
rep(st6, """    if (s.pump && d.sprayStart === null) { d.sprayStart = now; d.cycles = (d.cycles || 0) + 1; }   // R12 đếm số đợt""",
    """    const resumeAt = flow.get("restoreSprayingAt");   // Tuần 8: Node-RED vừa khôi phục bộ đếm giữa lúc bơm đang chạy
    if (resumeAt !== undefined && resumeAt !== null) flow.set("restoreSprayingAt", null);
    if (s.pump && d.sprayStart === null) {
        if (resumeAt) d.sprayStart = resumeAt;                               // đợt cũ đang chạy tiếp: không đếm thêm đợt
        else { d.sprayStart = now; d.cycles = (d.cycles || 0) + 1; }        // R12 đếm số đợt
    }""")

# ------------------------------------------------------------------ Snapshot + stats
snap = node("Dashboard: tổng hợp trạng thái")
rep(snap, """        lastAck: flow.get("lastAck") || null""", """        lastAck: flow.get("lastAck") || null,
        e2e: flow.get("e2e") || null,
        rtt: (flow.get("rtt") || []).slice(-40).map(r => r.ms)""")
st = node("Thống kê")
rep(st, """    config: flow.get("cfg")""", """    e2e: flow.get("e2e") || null,
    config: flow.get("cfg")""")

# ------------------------------------------------------------------ Node mới
mqtt_in = by_id["ps26000000000009"]
mqtt_in["wires"][0].append("ps26000000000085")
by_id["ps26000000000012"]["wires"][0].append("ps26000000000087")   # Mỗi phút -> SYNC
Y = 1700
new = [
    {"id": "ps26000000000080", "type": "comment", "z": Z,
     "name": "⑧ TUẦN 8 – Tích hợp đầu-cuối: seq/mất bản tin, khởi động lại, SYNC, lệnh quá hạn, ping, lưu bộ đếm",
     "info": "Xem sức khỏe: Dashboard (thẻ Kết nối đầu-cuối), http://localhost:1880/phunsuong/e2e, Telegram /ketnoi.\n"
             "Lệnh khi ESP32 offline bị chặn ngay trong node 'Gửi lệnh xuống thiết bị'.\n"
             "Gửi lại tin Telegram: node 'Telegram: kết quả gửi' + 'chờ gửi lại'.", "x": 400, "y": Y, "wires": []},
    fn("ps26000000000085", "Theo dõi đường truyền (seq)", 430, Y + 60, 2, [[LOG], ["ps26000000000086"]], r'''// Tuần 8: mọi bản tin JSON từ ESP32 V5.1 có "seq" tăng dần
//  - seq nhảy cóc  -> bản tin bị mất trên đường truyền (đếm, không báo từng cái)
//  - seq/up quay về nhỏ -> ESP32 vừa khởi động lại -> ghi DEVICE_REBOOT và đồng bộ lại luật (SYNC)
// Bản tin retained (broker phát lại khi Node-RED kết nối) không tính
if (msg.retain) return null;
let p = msg.payload;
if (Buffer.isBuffer(p)) p = p.toString();
if (typeof p === "string") { try { p = JSON.parse(p); } catch (e) { return null; } }
if (!p || typeof p !== "object" || typeof p.seq !== "number") return null;
const now = Date.now();
const L = flow.get("link") || { rx: 0, lost: 0, dup: 0, reboots: 0, lastSeq: null, lastUp: null, lastRxAt: 0, lastTelAt: 0, gapLogAt: 0, since: now };
// Dự phòng: đang nhận dữ liệu trực tiếp từ ESP32 thì chắc chắn ESP32 online (kể cả khi lỡ bản tin status retained)
let wasOff = false;
if (flow.get("online") !== true) { wasOff = flow.get("online") === false; flow.set("online", true); }
L.rx++; L.lastRxAt = now;
if (msg.topic.endsWith("/telemetry")) L.lastTelAt = now;
const out = [null, null];
let reboot = false, gap = 0;
if (L.lastSeq !== null) {
    if (p.seq > L.lastSeq + 1) gap = p.seq - L.lastSeq - 1;
    else if (p.seq <= L.lastSeq) {
        if (p.seq <= 3 || (typeof p.up === "number" && L.lastUp !== null && p.up + 5 < L.lastUp)) reboot = true;
        else L.dup++;
    }
} else if (typeof p.up === "number" && p.up < 20 && p.seq <= 5) {
    reboot = false;   // Node-RED vừa chạy, thiết bị cũng vừa chạy: không coi là khởi động lại
}
if (gap > 0) {
    L.lost += gap;
    if (now - L.gapLogAt > 60000) {   // ghi nhật ký tối đa 1 lần/phút
        L.gapLogAt = now;
        out[0] = { payload: { type: "NET", code: "SEQ_GAP", level: "warning", source: "node-red",
            msg: `Mất ${gap} bản tin (seq ${L.lastSeq} → ${p.seq}); tổng mất ${L.lost}/${L.rx + L.lost}` } };
    }
}
if (wasOff && !reboot) {
    out[0] = { payload: { type: "ALERT_CLEAR", code: "DEVICE_OFFLINE", level: "info", source: "node-red",
        msg: "Thiết bị online (suy ra từ dữ liệu nhận được)" } };
    out[1] = { why: "thiết bị vừa online lại" };
}
if (reboot) {
    L.reboots++;
    out[0] = { payload: { type: "EVENT", code: "DEVICE_REBOOT", level: "warning", source: "node-red",
        msg: `ESP32 khởi động lại (seq ${L.lastSeq} → ${p.seq}${typeof p.up === "number" ? ", chạy được " + p.up + " s" : ""}) – đồng bộ lại luật` } };
    out[1] = { why: "ESP32 vừa khởi động lại" };
}
if (typeof p.up === "number") L.lastUp = p.up;
L.lastSeq = p.seq;
flow.set("link", L);
const total = L.rx + L.lost;
node.status({ fill: L.lost ? "yellow" : "green", shape: "dot",
    text: `seq ${p.seq} · mất ${L.lost}/${total} · khởi động lại ${L.reboots}` });
return out;'''),
    {"id": "ps26000000000086", "type": "delay", "z": Z, "name": "chờ 3 s (state mới)", "pauseType": "delay",
     "timeout": "3", "timeoutUnits": "seconds", "rate": "1", "nbRateUnits": "1", "rateUnits": "second",
     "randomFirst": "1", "randomLast": "5", "randomUnits": "seconds", "drop": False, "allowrate": False,
     "outputs": 1, "x": 690, "y": Y + 60, "wires": [["ps26000000000087"]]},
    fn("ps26000000000087", "SYNC đồng bộ luật", 900, Y + 60, 2, [[SEND], [LOG]], r'''// Tuần 8: sau khi ESP32 khởi động lại / online lại, hoặc Node-RED lỡ thời điểm chuyển lịch (đang tắt lúc 8h, 18h),
// trạng thái thiết bị có thể trái với luật lịch R5. Kiểm tra lại mỗi phút và khi có sự kiện.
//  - Ngoài giờ mà ESP32 đang AUTO  -> gửi lại spray=off + hold (R5)
//  - Trong giờ mà ESP32 còn giữ MANUAL (hold) từ lịch đêm, chưa chạm hạn mức -> gửi mode=auto
// (R6 hạn mức tự ép lại trong node State + R6.) Người dùng vừa chủ động đổi chế độ (< 30 phút) thì tôn trọng.
const cfg = flow.get("cfg");
if (!cfg || flow.get("online") !== true) return null;
const st = flow.get("state") || {};
const phase = flow.get("phase");
if (!st.mode || !phase) return null;
const now = Date.now();
if (now - (context.get("last") || 0) < 20000) return null;
const um = flow.get("userModeAt");
if (um && now - um.at < 30 * 60000) return null;
const today = new Date().toLocaleDateString("sv-SE");
const d = flow.get("daily") || {};
const limitHit = d.day === today && !!d.limitHit;
const why = msg.why || "kiểm tra định kỳ";
let cmd = null, text = null;
if (phase === "night" && st.mode === "AUTO") {
    cmd = { cmd: "spray", value: "off", hold: true };
    text = `Ngoài giờ mà ESP32 đang AUTO (${why}) → gửi lại lệnh tắt phun + giữ MANUAL (R5)`;
} else if (phase === "day" && st.mode === "MANUAL" && st.hold === true && !limitHit) {
    cmd = { cmd: "mode", value: "auto" };
    text = `Trong giờ mà ESP32 còn giữ MANUAL từ lịch đêm (${why}) → gửi lại AUTO (bù lệnh vào giờ bị lỡ)`;
}
if (!cmd) return null;
context.set("last", now);
node.status({ fill: "blue", shape: "dot", text: `${new Date().toLocaleTimeString("vi-VN")} ${cmd.cmd}=${cmd.value}` });
return [{ payload: cmd, source: "SYNC" },
        { payload: { type: "RULE", code: "RESYNC", level: "info", source: "node-red", msg: text } }];'''),
    inj("ps26000000000081", "Mỗi 2 s", 130, Y + 120, [["ps26000000000082"]], repeat="2", once=True, delay="3"),
    fn("ps26000000000082", "Lệnh quá hạn + tổng hợp E2E", 430, Y + 120, 2, [[LOG], [TGSEND]], r'''// Tuần 8: (1) lệnh quá cfg.cmdTimeoutS chưa có ack -> báo "không phản hồi" cho người gửi
//         (2) tổng hợp sức khỏe đầu-cuối vào flow.e2e (Dashboard, /phunsuong/e2e, Telegram /ketnoi)
const cfg = flow.get("cfg");
if (!cfg) return null;
const now = Date.now();
const pending = flow.get("pending") || {};
const timedOut = flow.get("timedOut") || {};
const stats = flow.get("cmdStats") || { sent: 0, ok: 0, rejected: 0, timeout: 0, blocked: 0, late: 0 };
const ps = flow.get("pingStats") || { sent: 0, ok: 0, lost: 0, late: 0 };
const logs = [], replies = [];
for (const [id, p] of Object.entries(pending)) {
    if (now - p.ts < cfg.cmdTimeoutS * 1000) continue;
    delete pending[id];
    timedOut[id] = p;
    if (p.source === "ping") { ps.lost++; continue; }
    stats.timeout++;
    const what = `${p.cmd}${p.value === "" || p.value === undefined ? "" : "=" + p.value}`;
    const text = `ESP32 không phản hồi lệnh ${what} sau ${cfg.cmdTimeoutS} s – lệnh có thể chưa được thực hiện`;
    logs.push({ payload: { type: "CMD_TIMEOUT", code: what, level: "warning", source: p.source, msg: text } });
    if (p.source === "dashboard") flow.set("lastAck", { at: now, ok: false, title: "Không có phản hồi", cmd: p.cmd, value: p.value, msg: text, source: p.source });
    if (p.chatId) replies.push({ chatId: p.chatId, text: `⚠️ ${text}. Gõ /trangthai hoặc /ketnoi để kiểm tra.` });
}
for (const [id, p] of Object.entries(timedOut)) if (now - p.ts > 300000) delete timedOut[id];
flow.set("pending", pending); flow.set("timedOut", timedOut); flow.set("cmdStats", stats);

// đếm số ping đã gửi = ok + lost + đang chờ
const pingPending = Object.values(pending).filter(p => p.source === "ping").length;
ps.sent = ps.ok + ps.lost + pingPending;
flow.set("pingStats", ps);

const L = flow.get("link") || { rx: 0, lost: 0, dup: 0, reboots: 0, lastRxAt: 0, lastTelAt: 0 };
const rtt = (flow.get("rtt") || []).filter(r => now - r.t < 15 * 60000).map(r => r.ms).sort((a, b) => a - b);
const pct = q => rtt.length ? rtt[Math.min(rtt.length - 1, Math.floor(q * rtt.length))] : null;
const tg = flow.get("tgHealth") || { sendOkAt: 0, fails: 0, retries: 0, pollAt: 0 };
const hasTg = !!env.get("TELEGRAM_BOT_TOKEN");
const online = flow.get("online") === true;
const telAgeS = L.lastTelAt ? Math.round((now - L.lastTelAt) / 1000) : null;
const total = L.rx + L.lost;
const lossPct = total ? Math.round(L.lost / total * 1000) / 10 : 0;
const reasons = [];
let verdict = "ok";
if (!online) { verdict = "bad"; reasons.push("ESP32 offline (Last Will)"); }
else if (telAgeS === null || telAgeS > 30) { verdict = "bad"; reasons.push("Không có telemetry > 30 s"); }
if (lossPct > 5) { if (verdict === "ok") verdict = "warn"; reasons.push(`Mất ${lossPct} % bản tin`); }
if (pct(0.95) !== null && pct(0.95) > 2000) { if (verdict === "ok") verdict = "warn"; reasons.push(`Khứ hồi p95 ${pct(0.95)} ms > 2 s`); }
if (hasTg && tg.pollAt && now - tg.pollAt > 90000) { if (verdict === "ok") verdict = "warn"; reasons.push("Telegram không hỏi tin được > 90 s"); }
const recentTimeout = logs.length > 0 || (flow.get("lastTimeoutAt") || 0) > now - 120000;
if (logs.length) flow.set("lastTimeoutAt", now);
if (recentTimeout) { if (verdict === "ok") verdict = "warn"; reasons.push("Có lệnh không phản hồi trong 2 phút qua"); }
flow.set("e2e", {
    at: now, verdict, reasons, online, telAgeS,
    link: { rx: L.rx, lost: L.lost, lossPct, dup: L.dup, reboots: L.reboots, lastSeq: L.lastSeq },
    rtt: { n: rtt.length, last: (flow.get("rtt") || []).slice(-1).map(r => r.ms)[0] ?? null,
           avg: rtt.length ? Math.round(rtt.reduce((a, b) => a + b, 0) / rtt.length) : null,
           p50: pct(0.5), p95: pct(0.95), max: rtt.length ? rtt[rtt.length - 1] : null, sent: ps.sent, lost: ps.lost },
    cmd: stats,
    tg: { enabled: hasTg, pollAgeS: tg.pollAt ? Math.round((now - tg.pollAt) / 1000) : null,
          lastSendAgeS: tg.sendOkAt ? Math.round((now - tg.sendOkAt) / 1000) : null, fails: tg.fails, retries: tg.retries }
});
node.status({ fill: { ok: "green", warn: "yellow", bad: "red" }[verdict], shape: "dot",
    text: `E2E ${verdict} · khứ hồi ${pct(0.5) ?? "—"} ms · mất ${lossPct} %` });
return [logs.length ? logs : null, replies.length ? replies : null];'''),
    inj("ps26000000000083", "Mỗi 30 s (ping)", 150, Y + 180, [["ps26000000000084"]], repeat="30", once=True, delay="10"),
    fn("ps26000000000084", "Ping đo khứ hồi", 400, Y + 180, 1, [[SEND]], r'''// Tuần 8: đo độ trễ khứ hồi Node-RED -> broker -> ESP32 -> broker -> Node-RED bằng {"cmd":"ping"}
// (ESP32 V5.1 trả "pong" ngay, không đổi trạng thái; không ghi nhật ký)
if (flow.get("online") !== true) return null;
return { payload: { cmd: "ping" }, source: "ping" };'''),
    inj("ps26000000000088", "Mỗi 5 s (lưu)", 150, Y + 240, [["ps26000000000089"]], repeat="5", once=True, delay="10"),
    fn("ps26000000000089", "Lưu bộ đếm trong ngày", 420, Y + 240, 0, [], r'''// Tuần 8: lưu bộ đếm trong ngày ra file (mỗi 5 s, chỉ khi có thay đổi) để Node-RED khởi động lại giữa ngày
// không làm mất hạn mức R6 / số liệu R12
const cfg = flow.get("cfg");
if (!cfg || !cfg.stateFile) return null;
const today = new Date().toLocaleDateString("sv-SE");
const d0 = flow.get("daily") || {};
if (d0.day !== today) return null;
const d = Object.assign({}, d0);
let sprayingAt = null;
if (d.sprayStart) {   // gộp phần đang phun, nhớ mốc để đếm tiếp nếu Node-RED khởi động lại khi bơm còn chạy
    const t = Date.now();
    d.spraySec = (d.spraySec || 0) + (t - d.sprayStart) / 1000; d.sprayStart = null; sprayingAt = t;
}
const body = { day: today, daily: d, sprayingAt, dayStats: flow.get("dayStats") || null, dayAlerts: flow.get("dayAlerts") || null };
const key = JSON.stringify(body);
if (key === context.get("lastKey")) return null;
context.set("lastKey", key);
body.savedAt = new Date().toLocaleString("sv-SE");
try {
    fs.writeFileSync(cfg.stateFile + ".tmp", JSON.stringify(body, null, 1));
    fs.renameSync(cfg.stateFile + ".tmp", cfg.stateFile);   // ghi file tạm rồi đổi tên: không để file hỏng nửa chừng
    node.status({ fill: "green", shape: "dot", text: "đã lưu " + body.savedAt.slice(11) });
} catch (e) {
    node.status({ fill: "red", shape: "dot", text: e.message });
}
return null;''', libs=[{"var": "fs", "module": "fs"}]),
    {"id": "ps2600000000008a", "type": "delay", "z": Z, "name": "chờ gửi lại (Telegram)", "pauseType": "delayv",
     "timeout": "5", "timeoutUnits": "seconds", "rate": "1", "nbRateUnits": "1", "rateUnits": "second",
     "randomFirst": "1", "randomLast": "5", "randomUnits": "seconds", "drop": False, "allowrate": False,
     "outputs": 1, "x": 1330, "y": 1480, "wires": [[TGSEND]]},
    {"id": "ps2600000000008b", "type": "http in", "z": Z, "name": "", "url": "/phunsuong/e2e", "method": "get",
     "upload": False, "swaggerDoc": "", "x": 150, "y": Y + 300, "wires": [["ps2600000000008c"]]},
    fn("ps2600000000008c", "Sức khỏe đầu-cuối", 400, Y + 300, 1, [["ps2600000000008d"]], r'''// Tuần 8: http://localhost:1880/phunsuong/e2e – sức khỏe đầu-cuối dạng JSON
msg.payload = {
    e2e: flow.get("e2e") || null,
    rttSamples: (flow.get("rtt") || []).slice(-60),
    pendingCommands: Object.values(flow.get("pending") || {}).map(p => ({ cmd: p.cmd, value: p.value, source: p.source, ageMs: Date.now() - p.ts }))
};
return msg;'''),
    {"id": "ps2600000000008d", "type": "http response", "z": Z, "name": "", "statusCode": "", "headers": {},
     "x": 610, "y": Y + 300, "wires": []},
]
flow.extend(new)

# ------------------------------------------------------------------ Dashboard: thẻ Kết nối đầu-cuối + toast có tiêu đề
tpl = [n for n in flow if n["type"] == "ui-template"][0]
v = tpl["format"]


def vrep(old, new, cnt=1):
    global v
    assert v.count(old) == cnt, (old[:80], v.count(old))
    v = v.replace(old, new)


vrep("""        <strong>{{ toast.ok ? 'ESP32 đã thực hiện' : 'ESP32 từ chối' }}</strong><span>{{ toast.msg }}</span>""",
     """        <strong>{{ toast.title || (toast.ok ? 'ESP32 đã thực hiện' : 'ESP32 từ chối') }}</strong><span>{{ toast.msg }}</span>""")
vrep("""      <!-- ===== TUẦN 7: LUẬT NGHIỆP VỤ + BẤT THƯỜNG ===== -->""", """      <!-- ===== TUẦN 8: KẾT NỐI ĐẦU-CUỐI ===== -->
      <section class="card e2e">
        <div class="e2e-head">
          <h3>Kết nối đầu-cuối</h3>
          <span class="e2e-pill" :class="e2eVerdict">{{ { ok: 'Ổn định', warn: 'Cần chú ý', bad: 'Đứt kết nối' }[e2eVerdict] || 'Đang đo…' }}</span>
          <span v-if="e2e.reasons && e2e.reasons.length" class="e2e-why">{{ e2e.reasons.join(' · ') }}</span>
        </div>
        <div class="chain">
          <div class="hop" :class="e2e.online ? 'ok' : 'bad'"><b>ESP32</b><small>{{ e2e.online ? 'online' : 'offline' }} · dữ liệu {{ e2e.telAgeS ?? '—' }} s trước</small><small>khởi động lại {{ e2eL.reboots || 0 }} lần</small></div>
          <span class="arr">⇄</span>
          <div class="hop" :class="(e2eL.lossPct || 0) > 5 ? 'warn' : 'ok'"><b>MQTT broker</b><small>nhận {{ e2eL.rx || 0 }} bản tin</small><small>mất {{ e2eL.lost || 0 }} ({{ fmt(e2eL.lossPct || 0, 1) }} %)</small></div>
          <span class="arr">⇄</span>
          <div class="hop" :class="(e2eR.p95 || 0) > 2000 ? 'warn' : 'ok'"><b>Node-RED</b><small>khứ hồi TB {{ e2eR.avg ?? '—' }} ms</small><small>p95 {{ e2eR.p95 ?? '—' }} ms · ping mất {{ e2eR.lost || 0 }}/{{ e2eR.sent || 0 }}</small></div>
          <span class="arr">⇄</span>
          <div class="hop" :class="!e2eT.enabled ? 'off' : ((e2eT.pollAgeS ?? 999) > 90 ? 'warn' : 'ok')"><b>Dashboard · Telegram</b><small>{{ e2eT.enabled ? 'Telegram hỏi tin ' + (e2eT.pollAgeS ?? '—') + ' s trước' : 'chưa bật Telegram' }}</small><small>gửi lại {{ e2eT.retries || 0 }} · lỗi {{ e2eT.fails || 0 }}</small></div>
        </div>
        <div class="e2e-foot">
          <div class="cmdstat">
            <span>Lệnh gửi <b>{{ e2eC.sent || 0 }}</b></span><span>thực hiện <b>{{ e2eC.ok || 0 }}</b></span>
            <span>từ chối <b>{{ e2eC.rejected || 0 }}</b></span><span :class="{ hot: e2eC.timeout }">quá hạn <b>{{ e2eC.timeout || 0 }}</b></span>
            <span :class="{ hot: e2eC.blocked }">chặn khi offline <b>{{ e2eC.blocked || 0 }}</b></span>
          </div>
          <div class="rtt-bars" title="Độ trễ khứ hồi 40 lần ping gần nhất">
            <i v-for="(ms, i) in rttBars" :key="i" :style="{ height: ms.h + '%' }" :class="{ slow: ms.v > 1000 }"></i>
          </div>
        </div>
      </section>

      <!-- ===== TUẦN 7: LUẬT NGHIỆP VỤ + BẤT THƯỜNG ===== -->""")
vrep("""    alerts () { return this.s.alerts || [] },""", """    alerts () { return this.s.alerts || [] },
    e2e () { return this.s.e2e || {} },
    e2eVerdict () { return this.e2e.verdict || '' },
    e2eL () { return this.e2e.link || {} },
    e2eR () { return this.e2e.rtt || {} },
    e2eC () { return this.e2e.cmd || {} },
    e2eT () { return this.e2e.tg || {} },
    rttBars () {
      const r = this.s.rtt || []
      const mx = Math.max(200, ...r)
      return r.map(v => ({ v, h: Math.max(6, Math.round(v / mx * 100)) }))
    },""")
vrep(""".rules.w7 { grid-column: span 12;""", """.e2e { grid-column: span 12; display: flex; flex-direction: column; gap: 14px; }
.e2e-head { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.e2e-head h3 { margin: 0; }
.e2e-pill { padding: 4px 12px; border-radius: 999px; font-size: 13px; font-weight: 700; background: #eef2f1; color: var(--mut); }
.e2e-pill.ok { background: #dcfce7; color: #15803d; }
.e2e-pill.warn { background: #fef3c7; color: #b45309; }
.e2e-pill.bad { background: #fee2e2; color: #b91c1c; }
.e2e-why { font-size: 13px; color: #b45309; }
.chain { display: grid; grid-template-columns: 1fr auto 1fr auto 1fr auto 1fr; gap: 10px; align-items: stretch; }
.hop { border: 1px solid var(--line); border-left: 4px solid #94a3b8; border-radius: 12px; padding: 10px 12px; display: flex; flex-direction: column; gap: 2px; background: #fff; }
.hop b { font-size: 14px; }
.hop small { font-size: 12.5px; color: var(--mut); }
.hop.ok { border-left-color: #16a34a; }
.hop.warn { border-left-color: #f59e0b; }
.hop.bad { border-left-color: #dc2626; background: #fff5f5; }
.hop.off { border-left-color: #cbd5e1; }
.arr { align-self: center; color: var(--mut); font-size: 18px; }
.e2e-foot { display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; flex-wrap: wrap; }
.cmdstat { display: flex; gap: 14px; flex-wrap: wrap; font-size: 13.5px; color: var(--mut); }
.cmdstat b { color: var(--ink, #10231d); }
.cmdstat .hot b { color: #b91c1c; }
.rtt-bars { display: flex; align-items: flex-end; gap: 2px; height: 34px; min-width: 200px; }
.rtt-bars i { display: block; width: 5px; background: #5eead4; border-radius: 2px 2px 0 0; }
.rtt-bars i.slow { background: #f59e0b; }
@media (max-width: 900px) { .chain { grid-template-columns: 1fr; } .arr { transform: rotate(90deg); justify-self: center; } }
.rules.w7 { grid-column: span 12;""")
tpl["format"] = v

json.dump(flow, open(DST, "w", encoding="utf-8"), ensure_ascii=False, indent=4)
print("Đã ghi", DST, "–", len(flow), "node")
