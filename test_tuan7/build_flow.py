#!/usr/bin/env python3
"""Dựng flow Node-RED Tuần 7 từ flow Tuần 6.
Dùng: python3 build_flow.py <flow tuần 6> <flow tuần 7 đầu ra>"""
import json, sys

SRC, DST = sys.argv[1], sys.argv[2]
flow = json.load(open(SRC, encoding="utf-8"))
by_name = {n.get("name"): n for n in flow if n.get("name")}
by_id = {n["id"]: n for n in flow}


def node(name):
    return by_name[name]


def rep(n, old, new, cnt=1):
    f = n["func"]
    assert f.count(old) == cnt, (n["name"], old[:80], f.count(old))
    n["func"] = f.replace(old, new)


# ------------------------------------------------------------------ tab
tab = by_id["ps26000000000001"]
tab["label"] = "Phun sương – Tuần 7 (Luật nghiệp vụ + bất thường)"
tab["info"] = ("Đề tài 26 – Dàn phun sương (firmware V5). Tầng 3: luật R5–R8, E2 van cấp kẹt mở, "
               "R12 báo cáo ngày, R13 nhắc cảnh báo nghiêm trọng. Tầng 4: Dashboard 2.0 /dashboard/phunsuong "
               "và Telegram Bot. Luật R9–R11, E1, E3 chạy trên ESP32.")

# ------------------------------------------------------------------ Cấu hình
cfg_node = node("Cấu hình")
cfg_node["func"] = r'''// ====== CẤU HÌNH – SỬA Ở ĐÂY ======
// Thư mục ghi log: đặt biến môi trường PHUNSUONG_LOG_DIR nếu để project ở chỗ khác
const logDir = env.get("PHUNSUONG_LOG_DIR") || "D:/Code/IoT/phun-suong-vscode/log";
const cfg = {
    base: "phunsuong07/nhom07/garden01",  // PHẢI trùng topic gốc của ESP32 (xem dòng [SUB] trên Serial, bỏ đuôi /cmd)
    scheduleStartHour: 8,     // R5: từ giờ này cho phép chạy AUTO
    scheduleEndHour: 18,      // R5: từ giờ này tắt phun (ban đêm)
    dailySprayLimitS: 60,     // R6: tổng thời gian phun tối đa mỗi ngày (giây). Demo 60 s, thực tế ~1800 s
    leakDropPct: 5,           // R8: mực nước giảm từ 5% trở lên...
    leakWindowS: 60,          // ...trong 60 giây khi bơm và van cấp đều tắt => nghi rò rỉ
    // ---- TUẦN 7 ----
    stuckRisePct: 3,          // E2: bơm và van cấp đều tắt mà bồn TĂNG >= 3% trong leakWindowS => nghi van cấp kẹt mở
    reportHour: 18,           // R12: giờ gửi báo cáo ngày qua Telegram (mặc định = giờ tắt lịch R5)
    remindS: 120,             // R13: cảnh báo nghiêm trọng chưa ai xác nhận -> nhắc lại sau mỗi 120 s (thực tế ~900 s)
    remindMax: 3,             // R13: nhắc tối đa 3 lần
    logFile: logDir + "/phunsuong-log.csv",             // nhật ký sự kiện
    telemetryFile: logDir + "/phunsuong-telemetry.csv", // lịch sử số đo
    // ---- TUẦN 6: Telegram Bot ----
    telegram: {
        // Danh sách chat ID ĐƯỢC PHÉP điều khiển và nhận cảnh báo.
        // Lấy chat ID: nhắn /id cho bot, bot trả lời số ID -> dán vào đây, cách nhau dấu phẩy.
        // Chat ID của nhóm Telegram là số âm, ví dụ -1001234567890.
        allowedChatIds: [],
        alertRepeatS: 60          // cùng một cảnh báo không gửi lại trong 60 giây
    }
};
// Tên ngắn của các mã cảnh báo (dùng chung cho báo cáo R12, nhắc lại R13, Telegram)
const alertNames = {
    RAIN: "Có mưa", TANK_DRY: "Bồn cạn", OVERFLOW: "Bồn sắp tràn", DHT_FAULT: "Lỗi DHT22",
    LEVEL_FAULT: "Lỗi cảm biến mức nước", LEAK: "Nghi rò rỉ", DEVICE_SILENT: "Mất tín hiệu",
    DEVICE_OFFLINE: "Thiết bị offline", DAILY_LIMIT: "Hết hạn mức phun",
    FILL_NO_FLOW: "Không lên nước khi cấp", FILL_LOCK: "Khóa châm bồn", RAIN_SENSOR: "Cảm biến mưa lệch",
    VALVE_STUCK: "Nghi van cấp kẹt mở"
};
// Token bot KHÔNG để trong flow: đặt biến môi trường TELEGRAM_BOT_TOKEN (xem hướng dẫn)
// R7 (mất tín hiệu 30 s) chỉnh ở node "R7 Watchdog 30s"
flow.set("cfg", cfg);
flow.set("alertNames", alertNames);
if (!flow.get("history")) flow.set("history", []);
if (!flow.get("pending")) flow.set("pending", {});
if (!flow.get("activeAlerts")) flow.set("activeAlerts", {});
const hasToken = !!env.get("TELEGRAM_BOT_TOKEN");
node.status({ fill: hasToken ? "green" : "yellow", shape: "dot",
    text: cfg.base + (hasToken ? " · Telegram OK" : " · chưa có token Telegram") });
return null;'''

# ------------------------------------------------------------------ Telemetry + R8 + E2 + thống kê ngày
tel = node("Telemetry + R8 rò rỉ")
tel["name"] = "Telemetry + R8 rò rỉ + E2 kẹt van"
rep(tel, "// Xử lý telemetry: lưu số đo, R8 phát hiện rò rỉ, báo hết mất tín hiệu (R7), ghi lịch sử",
    "// Xử lý telemetry: lưu số đo, R8 rò rỉ + E2 van cấp kẹt mở, báo hết mất tín hiệu (R7), thống kê ngày (R12), ghi lịch sử")
rep(tel, """// R8: bơm và van cấp đều tắt mà mực nước vẫn giảm => nghi rò rỉ
const st = flow.get("state") || {};""", """// R8 + E2: bơm và van cấp đều tắt thì mực nước phải đứng yên.
//   giảm >= leakDropPct  => R8 nghi rò rỉ
//   tăng >= stuckRisePct => E2 nghi van cấp kẹt mở (ESP32 đã lệnh đóng nhưng nước vẫn vào)
const st = flow.get("state") || {};""")
rep(tel, """    } else if (drop < 1 && flow.get("leakAlert")) {
        flow.set("leakAlert", false);
        alerts.push({ payload: { type: "ALERT_CLEAR", code: "LEAK", level: "info", source: "node-red",
            msg: "Mực nước ổn định trở lại" } });
    }""", """    } else if (drop < 1 && flow.get("leakAlert")) {
        flow.set("leakAlert", false);
        alerts.push({ payload: { type: "ALERT_CLEAR", code: "LEAK", level: "info", source: "node-red",
            msg: "Mực nước ổn định trở lại" } });
    }
    const minLevel = Math.min(...win.map(s => s.level));
    const rise = t.level - minLevel;
    if (rise >= cfg.stuckRisePct && !flow.get("stuckAlert")) {
        flow.set("stuckAlert", true);
        alerts.push({ payload: { type: "ALERT", code: "VALVE_STUCK", level: "critical", source: "node-red",
            msg: `Nghi van cấp kẹt mở: bồn tăng ${rise.toFixed(1)}% trong ${cfg.leakWindowS}s khi van cấp đã đóng và bơm tắt` } });
    } else if (rise < 1 && flow.get("stuckAlert")) {
        flow.set("stuckAlert", false);
        alerts.push({ payload: { type: "ALERT_CLEAR", code: "VALVE_STUCK", level: "info", source: "node-red",
            msg: "Mực nước không còn tăng khi van cấp đóng" } });
    }""")
rep(tel, """// Lịch sử số đo (CSV) + giữ 120 mẫu gần nhất cho biểu đồ trên Dashboard""",
    """// R12: thống kê trong ngày (cao/thấp nhất) cho báo cáo cuối ngày
const today = new Date().toLocaleDateString("sv-SE");
let ds = flow.get("dayStats");
if (!ds || ds.day !== today) ds = { day: today, tMax: null, tMin: null, hMin: null, lvMin: null };
const upd = (k, v, fn) => { if (typeof v === "number") ds[k] = ds[k] === null ? v : fn(ds[k], v); };
upd("tMax", t.temp, Math.max); upd("tMin", t.temp, Math.min); upd("hMin", t.hum, Math.min); upd("lvMin", t.level, Math.min);
flow.set("dayStats", ds);

// Lịch sử số đo (CSV) + giữ 120 mẫu gần nhất cho biểu đồ trên Dashboard""")
rep(tel, """node.status({ fill: flow.get("leakAlert") ? "red" : "green", shape: "dot",""",
    """node.status({ fill: (flow.get("leakAlert") || flow.get("stuckAlert")) ? "red" : "green", shape: "dot",""")

# ------------------------------------------------------------------ State + R6: đếm số đợt, hold
st6 = node("State + R6 hạn mức phun")
rep(st6, """if (d.day !== today) d = { day: today, spraySec: 0, sprayStart: null, limitHit: false, lastEnforce: 0 };""",
    """if (d.day !== today) d = { day: today, spraySec: 0, sprayStart: null, limitHit: false, lastEnforce: 0, cycles: 0 };""")
rep(st6, """    if (s.pump && d.sprayStart === null) d.sprayStart = now;""",
    """    if (s.pump && d.sprayStart === null) { d.sprayStart = now; d.cycles = (d.cycles || 0) + 1; }   // R12 đếm số đợt""")
rep(st6, """// Đã vượt hạn mức mà bơm vẫn chạy => gửi lệnh tắt (tối đa 1 lần/10 s)
if (d.limitHit && st.pump && now - d.lastEnforce > 10000) {""", """// Đã vượt hạn mức mà bơm vẫn chạy HOẶC thiết bị còn AUTO (sẽ tự phun đợt sau) => gửi lệnh tắt + giữ MANUAL
// (tối đa 1 lần/10 s). Tuần 7: thêm điều kiện AUTO vì nếu chạm hạn mức đúng lúc bơm vừa tắt cuối đợt,
// bản Tuần 6 không gửi lệnh nào và ESP32 vẫn phun thêm một đợt.
if (d.limitHit && (st.pump || st.mode === "AUTO") && now - d.lastEnforce > 10000) {""")
rep(st6, """    cmd = { payload: { cmd: "spray", value: "off" }, source: "R6" };""",
    """    cmd = { payload: { cmd: "spray", value: "off", hold: true }, source: "R6" };   // hold: ESP32 giữ MANUAL (R11)""")

# ------------------------------------------------------------------ R5: hold ban đêm
r5 = node("R5 Lịch hoạt động")
rep(r5, """    return [{ payload: { cmd: "spray", value: "off" }, source: "R5" },""",
    """    // hold:true -> ESP32 giữ MANUAL qua đêm, không tự về AUTO theo R11
    return [{ payload: { cmd: "spray", value: "off", hold: true }, source: "R5" },""")

# ------------------------------------------------------------------ Gửi lệnh: tự thêm hold khi ngoài giờ / hết hạn mức
send = node("Gửi lệnh xuống thiết bị")
rep(send, """const payload = Object.assign({}, msg.payload, { id });""",
    """const payload = Object.assign({}, msg.payload, { id });
// Tuần 7 – R11: ngoài giờ (R5) hoặc đã hết hạn mức (R6) thì lệnh tay kèm hold:true
// để ESP32 giữ MANUAL, không tự về AUTO rồi phun lại ngoài ý muốn
const dly = flow.get("daily") || {};
const holdNeeded = flow.get("phase") === "night" || (dly.day === new Date().toLocaleDateString("sv-SE") && !!dly.limitHit);
const manualCmd = ["spray", "fill", "pump"].includes(payload.cmd) || (payload.cmd === "mode" && payload.value === "manual");
if (holdNeeded && manualCmd && payload.hold === undefined) payload.hold = true;""")
rep(send, """      level: "info", source, msg: `Gửi lệnh ${payload.cmd}${payload.value === undefined ? "" : "=" + payload.value}` + (msg.chatId ? ` (Telegram chat ${msg.chatId})` : "") } }""",
    """      level: "info", source, msg: `Gửi lệnh ${payload.cmd}${payload.value === undefined ? "" : "=" + payload.value}` +
        (payload.hold ? " (giữ MANUAL)" : "") + (msg.chatId ? ` (Telegram chat ${msg.chatId})` : "") } }""")

# ------------------------------------------------------------------ Ghi nhật ký: lưu thêm ts, đếm cảnh báo trong ngày, trạng thái xác nhận
logn = node("Ghi nhật ký")
rep(logn, """const act = flow.get("activeAlerts") || {};
if (e.type === "ALERT") act[e.code] = { code: e.code, level: e.level, msg: e.msg, since: time };
if (e.type === "ALERT_CLEAR") delete act[e.code];
flow.set("activeAlerts", act);""", """// Tuần 7: lưu thêm thời điểm + trạng thái xác nhận để R13 nhắc lại; đếm số cảnh báo trong ngày cho R12
const act = flow.get("activeAlerts") || {};
if (e.type === "ALERT") {
    const isNew = !act[e.code];
    act[e.code] = { code: e.code, level: e.level, msg: e.msg, since: time, ts: Date.now(),
        lastNotify: Date.now(), reminders: 0, acked: false, ackBy: null };
    if (isNew) {
        const today = time.slice(0, 10);
        let da = flow.get("dayAlerts");
        if (!da || da.day !== today) da = { day: today, counts: {} };
        da.counts[e.code] = (da.counts[e.code] || 0) + 1;
        flow.set("dayAlerts", da);
    }
}
if (e.type === "ALERT_CLEAR") delete act[e.code];
flow.set("activeAlerts", act);""")

# ------------------------------------------------------------------ Thống kê (/phunsuong/stats)
statn = node("Thống kê")
rep(statn, """    leakAlert: !!flow.get("leakAlert"),""", """    leakAlert: !!flow.get("leakAlert"),
    stuckAlert: !!flow.get("stuckAlert"),
    dayStats: flow.get("dayStats") || null,
    dayAlerts: flow.get("dayAlerts") || null,
    cycles: d.cycles || 0,
    activeAlerts: flow.get("activeAlerts") || {},""")

# ------------------------------------------------------------------ Dashboard snapshot
snap = node("Dashboard: tổng hợp trạng thái")
rep(snap, """        cfg: { tempOn: dev.tempOn ?? 32, tempOff: dev.tempOff ?? 30, humOn: dev.humOn ?? 60, humOff: dev.humOff ?? 70,
               startH: cfg.scheduleStartHour, endH: cfg.scheduleEndHour },""",
    """        cfg: { tempOn: dev.tempOn ?? 32, tempOff: dev.tempOff ?? 30, humOn: dev.humOn ?? 60, humOff: dev.humOff ?? 70,
               startH: cfg.scheduleStartHour, endH: cfg.scheduleEndHour,
               levels: dev.levels || [[32, 15, 20], [35, 30, 15], [38, 40, 10]], levelSave: dev.levelSave ?? 30,
               manSprayMaxS: dev.manSprayMaxS ?? 60, manTimeoutS: dev.manTimeoutS ?? 120,
               fillCheckS: dev.fillCheckS ?? 45, fillMaxTries: dev.fillMaxTries ?? 3, rainMismatchS: dev.rainMismatchS ?? 30,
               stuckRisePct: cfg.stuckRisePct, reportHour: cfg.reportHour, remindS: cfg.remindS, remindMax: cfg.remindMax },""")
rep(snap, """        daily: { spraySec: Math.round(spray), limit: cfg.dailySprayLimitS, limitHit: !!d.limitHit },""",
    """        daily: { spraySec: Math.round(spray), limit: cfg.dailySprayLimitS, limitHit: !!d.limitHit, cycles: d.cycles || 0 },""")
rep(snap, """        leakAlert: !!flow.get("leakAlert"),""", """        leakAlert: !!flow.get("leakAlert"),
        stuckAlert: !!flow.get("stuckAlert"),
        reportSent: flow.get("reportSentAt") || null,""")

# ------------------------------------------------------------------ Lệnh từ Dashboard: thêm xác nhận cảnh báo + mở khóa châm bồn
dash = node("Lệnh từ Dashboard")
dash["outputs"] = 2
dash["func"] = r'''// Lệnh bấm trên Dashboard -> kiểm tra hợp lệ -> gửi xuống ESP32 (qua node "Gửi lệnh xuống thiết bị")
// Tuần 7: nút "Đã biết – dừng nhắc" (R13, xử lý ngay tại Node-RED) và "Mở khóa châm bồn" (E1, gửi fillreset)
const p = msg.payload || {};
if (p.cmd === "ack") {
    const act = flow.get("activeAlerts") || {};
    const time = new Date().toLocaleString("sv-SE");
    const list = Object.values(act).filter(a => !a.acked);
    if (!list.length) return null;
    for (const a of list) { a.acked = true; a.ackBy = "Dashboard"; a.ackAt = time; }
    flow.set("activeAlerts", act);
    node.status({ fill: "green", shape: "dot", text: `xác nhận ${list.length} cảnh báo` });
    return [null, { payload: { type: "RULE", code: "ALERT_ACK", level: "info", source: "dashboard",
        msg: `Dashboard xác nhận ${list.length} cảnh báo: ${list.map(a => a.code).join(", ")} – dừng nhắc lại (R13)` } }];
}
const allowed = { mode: ["auto", "manual"], spray: ["on", "off"], fill: ["on", "off"], status: [undefined], fillreset: [undefined] };
if (!(p.cmd in allowed) || !allowed[p.cmd].includes(p.value)) {
    node.warn("Lệnh Dashboard không hợp lệ: " + JSON.stringify(p));
    return null;
}
const payload = p.value === undefined ? { cmd: p.cmd } : { cmd: p.cmd, value: p.value };
node.status({ fill: "blue", shape: "dot", text: JSON.stringify(payload) });
return [{ payload, source: "dashboard" }, null];'''
dash["wires"] = [["ps2600000000001b"], ["ps2600000000001e"]]

# ------------------------------------------------------------------ Telegram: lệnh mới
tgc = node("Telegram: kiểm tra chat ID + đổi lệnh")
tgc["outputs"] = 5
rep(tgc, """    return [null, null, null, { delay: 5000 }];""", """    return [null, null, null, { delay: 5000 }, null];""")
rep(tgc, """const cmds = [], replies = [], logs = [];""", """const cmds = [], replies = [], logs = [], reports = [];""")
rep(tgc, """    "/canhbao – các cảnh báo đang có\\n" +
    "/id – xem chat ID của bạn";""", """    "/canhbao – các cảnh báo đang có\\n" +
    "/xacnhan – đã biết các cảnh báo, dừng nhắc lại\\n" +
    "/mokhoacap – mở khóa châm bồn sau khi đã kiểm tra nguồn nước\\n" +
    "/baocao – báo cáo hôm nay (phun, nhiệt độ, cảnh báo)\\n" +
    "/id – xem chat ID của bạn";""")
rep(tgc, """    "/capnuoc_dong": { cmd: "fill", value: "off", say: "Đã gửi lệnh ĐÓNG VAN CẤP" }
};""", """    "/capnuoc_dong": { cmd: "fill", value: "off", say: "Đã gửi lệnh ĐÓNG VAN CẤP" },
    "/mokhoacap": { cmd: "fillreset", say: "Đã gửi lệnh MỞ KHÓA CHÂM BỒN" }
};
const names = flow.get("alertNames") || {};""")
rep(tgc, """            `⚙️ Bơm: <b>${st.pump ? "BẬT" : "TẮT"}</b> · Van cấp: <b>${st.fill ? "MỞ" : "ĐÓNG"}</b>` });""",
    """            `⚙️ Bơm: <b>${st.pump ? "BẬT" : "TẮT"}</b> · Van cấp: <b>${st.fill ? "MỞ" : "ĐÓNG"}</b>` +
            (st.sprayLv ? `\\n💦 Mức phun: <b>${st.sprayLv}</b> (phun ${st.sprayS} s / nghỉ ${st.pauseS} s)${st.sprayLim ? " – R10 hạ mức do bồn thấp" : ""}` : "") +
            (st.mode === "MANUAL" ? (st.hold ? "\\n✋ Đang giữ MANUAL (lịch / hạn mức)" : `\\n✋ Tự về AUTO sau ${st.manualLeftS} s`) : "") +
            (st.fillLock ? "\\n⛔ Đã KHÓA châm bồn – kiểm tra nguồn nước rồi gõ /mokhoacap" :
                (st.fillFails ? `\\n⚠️ Cấp nước hỏng ${st.fillFails} lần, thử lại sau ${st.fillRetryS} s` : "")) +
            (st.rainSensorOk === false ? "\\n⚠️ Cảm biến mưa báo lệch" : "") });""")
rep(tgc, """    if (cmd === "/canhbao") {
        const act = Object.values(flow.get("activeAlerts") || {});
        replies.push({ chatId, text: act.length ? "<b>⚠️ Cảnh báo đang có</b>\\n" + act.map(a => `• ${esc(a.msg)} <i>(từ ${esc(a.since.slice(11))})</i>`).join("\\n")
            : "✅ Không có cảnh báo nào." });
        continue;
    }""", """    if (cmd === "/canhbao") {
        const act = Object.values(flow.get("activeAlerts") || {});
        replies.push({ chatId, text: act.length ? "<b>⚠️ Cảnh báo đang có</b>\\n" + act.map(a => `• ${esc(a.msg)} <i>(từ ${esc(a.since.slice(11))}` +
                (a.acked ? `, đã xác nhận: ${esc(a.ackBy)}` : "") + ")</i>").join("\\n") +
                (act.some(a => !a.acked) ? "\\n\\nGõ /xacnhan để dừng nhắc lại." : "")
            : "✅ Không có cảnh báo nào." });
        continue;
    }
    if (cmd === "/xacnhan") {   // R13: người nhận đã biết -> dừng nhắc lại
        const act = flow.get("activeAlerts") || {};
        const list = Object.values(act).filter(a => !a.acked);
        if (!list.length) { replies.push({ chatId, text: "Không có cảnh báo nào cần xác nhận." }); continue; }
        const at = new Date().toLocaleString("sv-SE");
        for (const a of list) { a.acked = true; a.ackBy = who; a.ackAt = at; }
        flow.set("activeAlerts", act);
        logs.push({ payload: { type: "RULE", code: "ALERT_ACK", level: "info", source: "telegram",
            msg: `${who} xác nhận ${list.length} cảnh báo: ${list.map(a => a.code).join(", ")} – dừng nhắc lại (R13)` } });
        replies.push({ chatId, text: `👍 Đã ghi nhận ${who} xác nhận:\\n` + list.map(a => `• ${esc(names[a.code] || a.code)}`).join("\\n") +
            "\\nBot sẽ không nhắc lại các cảnh báo này. Khi lỗi hết, bot vẫn báo ✅." });
        continue;
    }
    if (cmd === "/baocao") { reports.push({ kind: "report", chatId }); continue; }""")
rep(tgc, """        cmds.push({ payload: { cmd: c.cmd, value: c.value }, source: "telegram", chatId });""",
    """        cmds.push({ payload: c.value === undefined ? { cmd: c.cmd } : { cmd: c.cmd, value: c.value }, source: "telegram", chatId });""")
rep(tgc, """return [cmds.length ? cmds : null, replies.length ? replies : null, logs.length ? logs : null, next];""",
    """return [cmds.length ? cmds : null, replies.length ? replies : null, logs.length ? logs : null, next, reports.length ? reports : null];""")
tgc["wires"].append(["ps26000000000072"])

# ------------------------------------------------------------------ Telegram: soạn tin cảnh báo (thêm mã mới + tin nhắc lại)
tga = node("Telegram: soạn tin cảnh báo")
rep(tga, """const e = msg.payload || {};
const key = e.type + ":" + e.code;""", """const e = msg.payload || {};
const key = e.type + ":" + e.code + (e.type === "REMIND" ? ":" + e.n : "");""")
rep(tga, """    DAILY_LIMIT:   ["⏱", "ĐÃ HẾT HẠN MỨC PHUN HÔM NAY", "Node-RED khóa phun đến hết ngày để tiết kiệm nước."]
};""", """    DAILY_LIMIT:   ["⏱", "ĐÃ HẾT HẠN MỨC PHUN HÔM NAY", "Node-RED khóa phun đến hết ngày để tiết kiệm nước."],
    // ---- Tuần 7 ----
    FILL_NO_FLOW:  ["🚱", "MỞ VAN CẤP MÀ BỒN KHÔNG LÊN NƯỚC", "Kiểm tra nước máy, khóa tổng và van cấp V2. ESP32 đã đóng van và sẽ tự thử lại."],
    FILL_LOCK:     ["⛔", "ĐÃ KHÓA CHÂM BỒN (HỎNG 3 LẦN LIỀN)", "Kiểm tra nguồn nước, sửa xong gõ /mokhoacap hoặc /capnuoc_mo để mở khóa."],
    RAIN_SENSOR:   ["🛠", "CẢM BIẾN MƯA BÁO LỆCH", "Ngõ DO và AO báo trái nhau. Lau tấm cảm biến, chỉnh biến trở module. Tạm thời hệ thống coi như có mưa (không phun)."],
    VALVE_STUCK:   ["🚨", "NGHI VAN CẤP KẸT MỞ", "Van cấp đã được lệnh đóng mà nước vẫn vào bồn – khóa van tay ngay để tránh tràn."]
};""")
rep(tga, """let text;
if (e.type === "ALERT") {
    text = `${t[0]} <b>${t[1]}</b>\\n${esc(e.msg)}\\n\\n` +
        `Số đo gần nhất: 🌡 ${f(tel.temp, 1)} °C · 💧 ${f(tel.hum, 0)} % · 🛢 bồn ${f(tel.level, 0)} %\\n` +
        (t[2] ? `👉 ${t[2]}\\n` : "") + `🕒 ${esc(e.time)}`;
} else {""", """let text;
if (e.type === "REMIND") {   // R13: nhắc lại cảnh báo nghiêm trọng chưa ai xác nhận
    text = `🔁 <b>NHẮC LẠI (${e.n}/${e.max}) – ${t[1]}</b>\\n${esc(e.msg)}\\n` +
        `Cảnh báo đã kéo dài ${Math.round(e.ageS / 60)} phút ${e.ageS % 60} giây và chưa ai xác nhận.\\n` +
        (t[2] ? `👉 ${t[2]}\\n` : "") + (e.n < e.max ? "Gõ /xacnhan để dừng nhắc lại." : "Đây là lần nhắc cuối.") + `\\n🕒 ${esc(e.time)}`;
} else if (e.type === "ALERT") {
    text = `${t[0]} <b>${t[1]}</b>\\n${esc(e.msg)}\\n\\n` +
        `Số đo gần nhất: 🌡 ${f(tel.temp, 1)} °C · 💧 ${f(tel.hum, 0)} % · 🛢 bồn ${f(tel.level, 0)} %\\n` +
        (t[2] ? `👉 ${t[2]}\\n` : "") + (e.level === "critical" ? "Gõ /xacnhan khi đã biết để dừng nhắc lại.\\n" : "") + `🕒 ${esc(e.time)}`;
} else {""")
rep(tga, """        LEVEL_FAULT: "lỗi cảm biến mức nước", DEVICE_SILENT: "mất tín hiệu", DEVICE_OFFLINE: "thiết bị offline", DAILY_LIMIT: "hạn mức phun" };""",
    """        LEVEL_FAULT: "lỗi cảm biến mức nước", DEVICE_SILENT: "mất tín hiệu", DEVICE_OFFLINE: "thiết bị offline", DAILY_LIMIT: "hạn mức phun",
        FILL_NO_FLOW: "lỗi cấp nước", FILL_LOCK: "khóa châm bồn", RAIN_SENSOR: "cảm biến mưa lệch", VALVE_STUCK: "van cấp kẹt mở" };""")

# ------------------------------------------------------------------ nút inject mới cho R5 hold + lệnh Tuần 7
# inject "Mỗi phút" nối thêm vào R12
by_id["ps26000000000012"]["wires"][0].append("ps26000000000072")

Y0 = 1500
new_nodes = [
    {"id": "ps26000000000070", "type": "comment", "z": "ps26000000000001",
     "name": "⑦ TUẦN 7 – R12 báo cáo ngày, R13 nhắc cảnh báo nghiêm trọng (E2 nằm trong node Telemetry)",
     "info": "R9–R11, E1, E3 chạy trên ESP32 (firmware V5).\nE2 van cấp kẹt mở: node 'Telemetry + R8 rò rỉ + E2 kẹt van'.\n"
             "R12: mỗi phút kiểm tra, đúng reportHour gửi báo cáo tới mọi chat ID được phép; /baocao xem bất cứ lúc nào.\n"
             "R13: cảnh báo critical chưa ai /xacnhan thì nhắc lại sau mỗi remindS giây, tối đa remindMax lần.",
     "x": 420, "y": Y0, "wires": []},
    {"id": "ps26000000000073", "type": "inject", "z": "ps26000000000001", "name": "Demo: gửi báo cáo ngay",
     "props": [{"p": "payload"}], "repeat": "", "crontab": "", "once": False, "onceDelay": 0.1, "topic": "",
     "payload": "now", "payloadType": "str", "x": 170, "y": Y0 + 60, "wires": [["ps26000000000072"]]},
    {"id": "ps26000000000072", "type": "function", "z": "ps26000000000001", "name": "R12 Báo cáo cuối ngày",
     "outputs": 2, "timeout": 0, "noerr": 0, "initialize": "", "finalize": "", "libs": [],
     "x": 440, "y": Y0 + 60, "wires": [["ps26000000000034"], ["ps2600000000001e"]],
     "func": r'''// R12: Báo cáo cuối ngày qua Telegram
// Vào: "Mỗi phút" (đúng giờ cfg.reportHour thì gửi 1 lần/ngày) | nút demo (payload "now") | lệnh /baocao (kind "report")
const cfg = flow.get("cfg");
if (!cfg) return null;
const now = new Date();
const today = now.toLocaleDateString("sv-SE");
let target = null, why = "";
if (msg.kind === "report") { target = [String(msg.chatId)]; why = " (theo yêu cầu /baocao)"; }
else if (msg.payload === "now") { target = "all"; why = " (nút demo)"; }
else {
    if (now.getHours() !== cfg.reportHour || context.get("sentDay") === today) return null;
    context.set("sentDay", today);
    target = "all";
}
const tg = cfg.telegram || {};
const envIds = String(env.get("TELEGRAM_ALLOWED_IDS") || "").split(",").map(s => s.trim()).filter(Boolean);
const ids = target === "all" ? [...new Set([...(tg.allowedChatIds || []).map(String), ...envIds])] : target;

const names = flow.get("alertNames") || {};
const d0 = flow.get("daily") || {};
const d = d0.day === today ? d0 : { spraySec: 0, sprayStart: null, cycles: 0, limitHit: false };
const spray = Math.round((d.spraySec || 0) + (d.sprayStart ? (Date.now() - d.sprayStart) / 1000 : 0));
const ds0 = flow.get("dayStats") || {};
const ds = ds0.day === today ? ds0 : {};
const da0 = flow.get("dayAlerts") || {};
const counts = da0.day === today ? da0.counts : {};
const lat = flow.get("latency") || [];
const tel = flow.get("telemetry") || {};
const act = Object.values(flow.get("activeAlerts") || {});
const n = (v, k = 1) => (typeof v === "number") ? v.toFixed(k).replace(".", ",") : "—";
const dur = s => s < 60 ? `${s} s` : `${Math.floor(s / 60)} ph ${s % 60} s`;
const pct = Math.round(spray / cfg.dailySprayLimitS * 100);
const alertList = Object.entries(counts).sort((a, b) => b[1] - a[1]).map(([c, k]) => `${names[c] || c} ×${k}`);
const nAlerts = Object.values(counts).reduce((a, b) => a + b, 0);
const esc = s => String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

const text = `📋 <b>BÁO CÁO NGÀY ${today.split("-").reverse().join("/")}</b> · ${now.toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" })}\n` +
    `💦 Thời gian phun: <b>${dur(spray)}</b> / hạn mức ${dur(cfg.dailySprayLimitS)} (${pct} %)` + (d.limitHit ? " – đã chạm hạn mức" : "") + `\n` +
    `🔁 Số đợt phun: <b>${d.cycles || 0}</b>\n` +
    `🌡 Nhiệt độ: cao nhất <b>${n(ds.tMax)} °C</b> · thấp nhất ${n(ds.tMin)} °C\n` +
    `💧 Độ ẩm thấp nhất: ${n(ds.hMin, 0)} %\n` +
    `🛢 Bồn thấp nhất: ${n(ds.lvMin, 0)} % · hiện tại <b>${n(tel.level, 0)} %</b>\n` +
    (nAlerts ? `⚠️ Cảnh báo trong ngày (${nAlerts}): ${esc(alertList.join(", "))}\n` : "✅ Không có cảnh báo nào trong ngày\n") +
    (act.length ? `🔴 Đang hiệu lực: ${esc(act.map(a => names[a.code] || a.code).join(", "))}\n` : "") +
    `📡 Lệnh điều khiển: độ trễ TB ${lat.length ? Math.round(lat.reduce((a, b) => a + b, 0) / lat.length) + " ms" : "—"}`;

flow.set("reportSentAt", now.toLocaleString("sv-SE"));
node.status({ fill: "green", shape: "dot", text: `đã gửi ${now.toLocaleTimeString("vi-VN")} → ${ids.length} chat${why}` });
return [ids.length ? ids.map(chatId => ({ chatId, text })) : null,
    { payload: { type: "RULE", code: "DAILY_REPORT", level: "info", source: "node-red",
        msg: `Báo cáo ngày: phun ${dur(spray)} (${pct}% hạn mức), ${d.cycles || 0} đợt, ${nAlerts} cảnh báo → ${ids.length} chat` + why } }];'''},
    {"id": "ps26000000000074", "type": "inject", "z": "ps26000000000001", "name": "Mỗi 10 s",
     "props": [{"p": "payload"}], "repeat": "10", "crontab": "", "once": True, "onceDelay": "5", "topic": "",
     "payload": "", "payloadType": "date", "x": 140, "y": Y0 + 120, "wires": [["ps26000000000075"]]},
    {"id": "ps26000000000075", "type": "function", "z": "ps26000000000001", "name": "R13 Nhắc cảnh báo nghiêm trọng",
     "outputs": 2, "timeout": 0, "noerr": 0, "initialize": "", "finalize": "", "libs": [],
     "x": 440, "y": Y0 + 120, "wires": [["ps26000000000037"], ["ps2600000000001e"]],
     "func": r'''// R13: cảnh báo mức critical còn hiệu lực mà chưa ai xác nhận (/xacnhan hoặc nút trên Dashboard)
// -> nhắc lại sau mỗi cfg.remindS giây, tối đa cfg.remindMax lần. Hết lỗi (ALERT_CLEAR) thì tự dừng.
const cfg = flow.get("cfg");
if (!cfg) return null;
const act = flow.get("activeAlerts") || {};
const now = Date.now();
const time = new Date().toLocaleString("sv-SE");
const reminds = [], logs = [];
let waiting = 0;
for (const a of Object.values(act)) {
    if (a.level !== "critical" || a.acked) continue;
    if ((a.reminders || 0) >= cfg.remindMax) continue;
    waiting++;
    if (now - (a.lastNotify || a.ts || now) < cfg.remindS * 1000) continue;
    a.reminders = (a.reminders || 0) + 1;
    a.lastNotify = now;
    const ageS = Math.round((now - (a.ts || now)) / 1000);
    reminds.push({ payload: { type: "REMIND", code: a.code, level: a.level, msg: a.msg, n: a.reminders,
        max: cfg.remindMax, ageS, time } });
    logs.push({ payload: { type: "RULE", code: "ALERT_REMIND", level: "warning", source: "node-red",
        msg: `Nhắc lại lần ${a.reminders}/${cfg.remindMax}: ${a.code} – chưa ai xác nhận sau ${ageS}s` } });
}
flow.set("activeAlerts", act);
node.status({ fill: waiting ? "red" : "green", shape: "dot",
    text: waiting ? `${waiting} cảnh báo chờ xác nhận` : "không có cảnh báo chờ xác nhận" });
return [reminds.length ? reminds : null, logs.length ? logs : null];'''},
]
flow.extend(new_nodes)

# inject demo: kiểm tra van cấp kẹt / gửi fillreset
for n in flow:
    if n.get("type") == "inject" and n.get("name") == "Lệnh: hỏi trạng thái":
        y = n["y"]
flow.append({"id": "ps26000000000076", "type": "inject", "z": "ps26000000000001", "name": "Lệnh: mở khóa châm bồn",
             "props": [{"p": "payload"}], "repeat": "", "crontab": "", "once": False, "onceDelay": 0.1, "topic": "",
             "payload": '{"cmd":"fillreset"}', "payloadType": "json", "x": 170, "y": y + 40,
             "wires": [["ps2600000000001b"]]})

# Comment Telegram cập nhật danh sách lệnh
for n in flow:
    if n.get("type") == "comment" and n.get("name", "").startswith("⑥"):
        n["info"] = n["info"].replace("/canhbao /id /help", "/canhbao /xacnhan /mokhoacap /baocao /id /help")

# ------------------------------------------------------------------ Giao diện Dashboard
tpl = [n for n in flow if n["type"] == "ui-template"][0]
v = tpl["format"]


def vrep(old, new, cnt=1):
    global v
    assert v.count(old) == cnt, (old[:80], v.count(old))
    v = v.replace(old, new)


vrep("""    <div v-if="alerts.length" class="alert-bar">
      <div v-for="a in alerts" :key="a.code" class="alert-chip" :class="a.level">
        <strong>{{ alertTitle(a.code) }}</strong><span>{{ a.msg }}</span>
      </div>
    </div>""", """    <div v-if="alerts.length" class="alert-bar">
      <div v-for="a in alerts" :key="a.code" class="alert-chip" :class="a.level">
        <strong>{{ alertTitle(a.code) }}</strong><span>{{ a.msg }}</span>
        <em v-if="a.acked" class="ack">✓ {{ a.ackBy }} đã xác nhận</em>
        <em v-else-if="a.level === 'critical' && a.reminders" class="ack warn">đã nhắc {{ a.reminders }}/{{ cfgv.remindMax }}</em>
      </div>
      <button v-if="unacked" class="btn ack-btn" @click="cmd('ack')">Đã biết – dừng nhắc lại ({{ unacked }})</button>
    </div>""")
vrep("""            <span class="chip" v-if="st.stateSec !== undefined">{{ stateLabelShort }} · {{ fmtDur(st.stateSec) }}</span>""",
     """            <span class="chip" v-if="st.stateSec !== undefined">{{ stateLabelShort }} · {{ fmtDur(st.stateSec) }}</span>
            <span class="chip chip-lv" v-if="mode === 'AUTO' && st.sprayLv && (st.state === 'SPRAYING' || st.state === 'PAUSE')">Mức phun {{ st.sprayLv }} · {{ st.sprayS }} s / nghỉ {{ st.pauseS }} s<template v-if="st.sprayLim"> · R10 bồn thấp</template></span>
            <span class="chip chip-man" v-if="mode === 'MANUAL'">{{ st.hold ? 'Giữ MANUAL (lịch / hạn mức)' : 'Tự về AUTO sau ' + fmtDur(manualLeft) }}</span>""")
vrep("""            <p class="lvl-text" :class="levelClass">{{ levelText }}</p>""",
     """            <p class="lvl-text" :class="levelClass">{{ levelText }}</p>
            <p v-if="st.fillLock" class="lvl-text lv-bad">⛔ Đã khóa châm bồn – kiểm tra nguồn nước</p>
            <p v-else-if="st.fillFails" class="lvl-text lv-low">⚠️ Cấp nước hỏng {{ st.fillFails }}/{{ cfgv.fillMaxTries }} lần · thử lại sau {{ fmtDur(st.fillRetryS || 0) }}</p>
            <button v-if="st.fillLock || st.fillFails" class="btn sky small" @click="cmd('fillreset')" :disabled="busy">Mở khóa châm bồn</button>""")
vrep("""      <!-- ===== NHẬT KÝ ===== -->""", """      <!-- ===== TUẦN 7: LUẬT NGHIỆP VỤ + BẤT THƯỜNG ===== -->
      <section class="card rules w7">
        <h3>Luật nghiệp vụ &amp; tình huống bất thường</h3>
        <div class="rule">
          <span class="tag">R9</span>
          <div class="grow"><b>Mức phun theo nhiệt độ</b>
            <div class="lv-row">
              <span v-for="(l, i) in cfgv.levels" :key="i" class="lv" :class="{ cur: curLevel === i + 1 }">
                M{{ i + 1 }} · ≥{{ l[0] }}°C<br><small>{{ l[1] }} s / {{ l[2] }} s</small>
              </span>
            </div>
          </div>
        </div>
        <div class="rule">
          <span class="tag" :class="{ amber: st.sprayLim }">R10</span><div><b>Tiết kiệm nước</b><p>Bồn &lt; {{ cfgv.levelSave }} % chỉ phun mức 1{{ st.sprayLim ? ' · đang áp dụng' : '' }}</p></div>
        </div>
        <div class="rule">
          <span class="tag" :class="{ amber: mode === 'MANUAL' }">R11</span><div><b>Lệnh tay có thời hạn</b><p>Bơm tay tự tắt sau {{ fmtDur(cfgv.manSprayMaxS) }} · về AUTO sau {{ fmtDur(cfgv.manTimeoutS) }}<template v-if="mode === 'MANUAL'"> · {{ st.hold ? 'đang giữ MANUAL' : 'còn ' + fmtDur(manualLeft) }}</template></p></div>
        </div>
        <div class="rule">
          <span class="tag" :class="{ red: st.fillLock, amber: st.fillFails && !st.fillLock }">E1</span><div><b>Mất nước cấp</b><p>{{ st.fillLock ? 'Đã khóa châm bồn' : (st.fillFails ? 'Hỏng ' + st.fillFails + '/' + cfgv.fillMaxTries + ' lần, đang chờ thử lại' : 'Van mở ' + cfgv.fillCheckS + ' s phải lên ≥ 2 % · bình thường') }}</p></div>
        </div>
        <div class="rule">
          <span class="tag" :class="{ red: s.stuckAlert }">E2</span><div><b>Van cấp kẹt mở</b><p>{{ s.stuckAlert ? 'Nước vẫn vào khi van đã đóng!' : 'Van đóng mà bồn tăng ≥ ' + cfgv.stuckRisePct + ' % → báo · bình thường' }}</p></div>
        </div>
        <div class="rule">
          <span class="tag" :class="{ amber: st.rainSensorOk === false }">E3</span><div><b>Cảm biến mưa lệch</b><p>{{ st.rainSensorOk === false ? 'DO và AO báo trái nhau – tạm coi là mưa' : 'DO và AO khớp nhau' }}</p></div>
        </div>
        <div class="rule">
          <span class="tag">R12</span><div><b>Báo cáo ngày (Telegram)</b><p>Lúc {{ cfgv.reportHour }}h · {{ daily.cycles || 0 }} đợt phun hôm nay{{ s.reportSent ? ' · gửi gần nhất ' + s.reportSent.slice(11, 16) : '' }}</p></div>
        </div>
        <div class="rule">
          <span class="tag" :class="{ red: unacked }">R13</span><div><b>Nhắc cảnh báo nghiêm trọng</b><p>Mỗi {{ fmtDur(cfgv.remindS) }}, tối đa {{ cfgv.remindMax }} lần đến khi xác nhận{{ unacked ? ' · ' + unacked + ' cảnh báo chờ' : '' }}</p></div>
        </div>
      </section>

      <!-- ===== NHẬT KÝ ===== -->""")
vrep("""    alerts () { return this.s.alerts || [] },""", """    alerts () { return this.s.alerts || [] },
    unacked () { return this.alerts.filter(a => !a.acked).length },
    curLevel () { return (this.st.state === 'SPRAYING' || this.st.state === 'PAUSE') ? this.st.sprayLv : 0 },
    manualLeft () {
      // đếm lùi trên trình duyệt giữa hai bản tin state
      const base = Number(this.st.manualLeftS)
      if (!isFinite(base) || base < 0) return 0
      return Math.max(0, base - Math.round((this.now - (this.st.ts || this.now)) / 1000))
    },""")
vrep("""    cfgv () { return this.s.cfg || { tempOn: 32, tempOff: 30, humOn: 60, humOff: 70, startH: 8, endH: 18 } },""",
     """    cfgv () { return this.s.cfg || { tempOn: 32, tempOff: 30, humOn: 60, humOff: 70, startH: 8, endH: 18, levels: [], remindMax: 3 } },""")
vrep("""        RAIN: 'Có mưa', TANK_DRY: 'Bồn cạn', OVERFLOW: 'Bồn sắp tràn', DHT_FAULT: 'Lỗi DHT22', LEVEL_FAULT: 'Lỗi cảm biến mực nước' })[c] || c""",
     """        RAIN: 'Có mưa', TANK_DRY: 'Bồn cạn', OVERFLOW: 'Bồn sắp tràn', DHT_FAULT: 'Lỗi DHT22', LEVEL_FAULT: 'Lỗi cảm biến mực nước',
        FILL_NO_FLOW: 'Không lên nước', FILL_LOCK: 'Khóa châm bồn', RAIN_SENSOR: 'Cảm biến mưa lệch', VALVE_STUCK: 'Van cấp kẹt mở' })[c] || c""")
vrep("""        R5: 'Luật R5', R6: 'Luật R6' })[s] || s || ''""", """        R5: 'Luật R5', R6: 'Luật R6' })[s] || s || ''""")
vrep("""      if (this.mode === 'MANUAL') return 'Chế độ tay: chỉ phun khi có lệnh.'""",
     """      if (this.mode === 'MANUAL') return this.st.hold ? 'Chế độ tay (giữ theo lịch / hạn mức): chỉ phun khi có lệnh.' : 'Chế độ tay: chỉ phun khi có lệnh, tự về AUTO khi hết hạn (R11).'""")
vrep(""".alert-chip.info { background: #f0f9ff; border-color: #bae6fd; color: #075985; }""",
     """.alert-chip.info { background: #f0f9ff; border-color: #bae6fd; color: #075985; }
.alert-chip .ack { margin-left: auto; font-style: normal; font-size: 12px; font-weight: 600; white-space: nowrap; color: #15803d; }
.alert-chip .ack.warn { color: #b45309; }
.ack-btn { align-self: flex-start; background: #fff; border: 1px solid #fecaca; color: #991b1b; padding: 8px 14px; border-radius: 12px; font-weight: 700; cursor: pointer; }
.chip-lv { background: #ecfdf8; color: #0f766e; }
.chip-man { background: #fffbeb; color: #b45309; }
.btn.small { padding: 6px 12px; font-size: 13px; margin-top: 6px; }
.w7 .lv-row { display: flex; gap: 5px; margin-top: 6px; flex-wrap: nowrap; }
.w7 .lv { padding: 4px 6px; white-space: nowrap; border-radius: 10px; border: 1px solid var(--line); font-size: 12px; line-height: 1.35; color: var(--mut); background: #fff; }
.w7 .lv.cur { border-color: #0f766e; background: #ecfdf8; color: #0f766e; font-weight: 700; }
.tag.amber { background: #fef3c7; color: #b45309; }
.rules.w7 { grid-column: span 12; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); column-gap: 22px; }
.rules.w7 h3 { grid-column: 1 / -1; }
.rules.w7 .rule:nth-of-type(-n+4) { border-top: 0; padding-top: 2px; }
@media (max-width: 1200px) { .rules.w7 { grid-template-columns: repeat(2, minmax(0, 1fr)); } .rules.w7 .rule:nth-of-type(-n+4) { border-top: 1px solid var(--line); } }
@media (max-width: 760px) { .rules.w7 { grid-template-columns: 1fr; } }""")
tpl["format"] = v

json.dump(flow, open(DST, "w", encoding="utf-8"), ensure_ascii=False, indent=4)
print("Đã ghi", DST, "–", len(flow), "node")
