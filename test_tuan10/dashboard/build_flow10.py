# -*- coding: utf-8 -*-
"""Tuần 10 – Dashboard mới: lấy flow tuần 9, chỉ thay các node phục vụ giao diện.
  - ui-template "Giao diện phun sương"   : giao diện mới (template.vue)
  - ui-theme                              : tông navy
  - function "Dashboard: tổng hợp trạng thái": thêm lịch sử 60 phút, trạng thái MQTT, nhật ký lệnh, thống kê lệnh
  - function "Lệnh từ Dashboard"          : cho phép thêm lệnh pump on/off (firmware đã hỗ trợ)
  - THÊM: node status (theo dõi kết nối MQTT) + function "Dashboard: trạng thái MQTT"
Không đổi: topic MQTT, luật R1–R13/E1–E3, các function xử lý dữ liệu, Telegram, firmware.
Dùng: python3 build_flow10.py <flow tuần 9 vào> <flow tuần 10 ra> <template.vue>"""
import json, sys

src, dst, tpl = sys.argv[1], sys.argv[2], sys.argv[3]
flow = json.load(open(src, encoding="utf-8"))
by = {n["id"]: n for n in flow}
def node(name):
    m = [n for n in flow if n.get("name") == name]
    assert len(m) == 1, name
    return m[0]

TAB = "ps26000000000001"
by[TAB]["label"] = "Phun sương – Tuần 10 (Dashboard mới)"

# ---- 1. giao diện
t = [n for n in flow if n["type"] == "ui-template"][0]
t["format"] = open(tpl, encoding="utf-8").read()
t["name"] = "Giao diện Smart Misting System"

# ---- 2. theme navy
th = [n for n in flow if n["type"] == "ui-theme"][0]
th["name"] = "Navy – Smart Misting"
th["colors"] = {"surface": "#0b1f3a", "primary": "#0b1f3a", "bgPage": "#eef2f7", "groupBg": "#eef2f7", "groupOutline": "#eef2f7"}
by["ps26000000000039"]["name"] = "Smart Misting System"
by["ps2600000000003b"]["name"] = "Giám sát & điều khiển"

# ---- 3. tổng hợp trạng thái cho Dashboard
dash = node("Dashboard: tổng hợp trạng thái")
dash["func"] = r'''// Gom toàn bộ trạng thái thành 1 bản tin cho Dashboard (chờ 300 ms để gộp nhiều thay đổi liền nhau)
// Tuần 10: + lịch sử số đo 60 phút cho biểu đồ, trạng thái kết nối MQTT, nhật ký lệnh/ACK, thống kê lệnh
// Chỉ ĐỌC flow context – không đổi dữ liệu của các luật.
if (context.get("timer")) return null;
context.set("timer", setTimeout(() => {
    context.set("timer", null);
    const cfg = flow.get("cfg") || {};
    const dev = flow.get("devcfg") || {};
    const d = flow.get("daily") || {};
    const now = Date.now();
    const spray = (d.spraySec || 0) + (d.sprayStart ? (now - d.sprayStart) / 1000 : 0);
    const levelOrder = { critical: 0, warning: 1, info: 2 };
    const alerts = Object.values(flow.get("activeAlerts") || {})
        .sort((x, y) => (levelOrder[x.level] ?? 3) - (levelOrder[y.level] ?? 3));
    const series = (flow.get("series") || []).slice(-90)
        .map(p => ({ t: p.ts, temp: p.temp, hum: p.hum, level: p.level }));
    // Lịch sử cho biểu đồ: chỉ số đo THẬT nhận từ telemetry, tối đa 720 mẫu (60 phút với chu kỳ 5 s)
    const tel = flow.get("telemetry") || {};
    let hist = context.get("hist");
    if (!hist) hist = series.slice();
    if (tel.ts && (!hist.length || hist[hist.length - 1].t !== tel.ts))
        hist.push({ t: tel.ts, temp: tel.temp, hum: tel.hum, level: tel.levelOk === false ? null : tel.level });
    while (hist.length > 720 || (hist.length && now - hist[0].t > 3600000)) hist.shift();
    context.set("hist", hist);
    const history = flow.get("history") || [];
    const CMD_TYPES = ["CMD", "ACK", "CMD_TIMEOUT", "CMD_BLOCKED"];
    node.send({ payload: {
        kind: "snapshot",
        serverNow: now,
        base: cfg.base,
        online: flow.get("online") !== false && !!flow.get("telemetry"),
        mqtt: flow.get("mqttConn") || null,
        phase: flow.get("phase") || "day",
        cfg: { tempOn: dev.tempOn ?? 32, tempOff: dev.tempOff ?? 30, humOn: dev.humOn ?? 60, humOff: dev.humOff ?? 70,
               startH: cfg.scheduleStartHour, endH: cfg.scheduleEndHour,
               levels: dev.levels || [[32, 15, 20], [35, 30, 15], [38, 40, 10]], levelSave: dev.levelSave ?? 30,
               manSprayMaxS: dev.manSprayMaxS ?? 60, manTimeoutS: dev.manTimeoutS ?? 120,
               fillCheckS: dev.fillCheckS ?? 45, fillMaxTries: dev.fillMaxTries ?? 3, rainMismatchS: dev.rainMismatchS ?? 30,
               stuckRisePct: cfg.stuckRisePct, reportHour: cfg.reportHour, remindS: cfg.remindS, remindMax: cfg.remindMax },
        tel,
        state: flow.get("state") || {},
        daily: { spraySec: Math.round(spray), limit: cfg.dailySprayLimitS, limitHit: !!d.limitHit, cycles: d.cycles || 0 },
        alerts,
        leakAlert: !!flow.get("leakAlert"),
        stuckAlert: !!flow.get("stuckAlert"),
        reportSent: flow.get("reportSentAt") || null,
        series,
        hist,
        log: history.slice(-80).reverse(),
        cmdLog: history.filter(e => CMD_TYPES.includes(e.type)).slice(-8).reverse(),
        cmdStats: flow.get("cmdStats") || null,
        lastAck: flow.get("lastAck") || null,
        e2e: flow.get("e2e") || null,
        rtt: (flow.get("rtt") || []).slice(-40).map(r => r.ms)
    } });
    node.status({ fill: "green", shape: "dot", text: "cập nhật " + new Date().toLocaleTimeString("vi-VN") });
}, 300));
return null;
'''

# ---- 4. lệnh từ Dashboard: thêm pump
cmdn = node("Lệnh từ Dashboard")
old = 'const allowed = { mode: ["auto", "manual"], spray: ["on", "off"], fill: ["on", "off"], status: [undefined], fillreset: [undefined] };'
assert old in cmdn["func"]
cmdn["func"] = cmdn["func"].replace(old,
    '// Tuần 10: thêm pump (bơm trực tiếp) – firmware V5.2 đã có lệnh pump = p1/p0, R4 vẫn chặn khi bồn cạn\n'
    'const allowed = { mode: ["auto", "manual"], spray: ["on", "off"], pump: ["on", "off"], fill: ["on", "off"], status: [undefined], fillreset: [undefined] };')

# ---- 5. theo dõi kết nối MQTT (node mới, chỉ phục vụ Dashboard)
mqin = [n for n in flow if n["type"] == "mqtt in"][0]
x, y = dash["x"], dash["y"]
flow.append({"id": "ps26000000000101", "type": "status", "z": TAB, "name": "Trạng thái kết nối MQTT",
             "scope": [mqin["id"]], "x": x - 200, "y": y + 80, "wires": [["ps26000000000102"]]})
flow.append({"id": "ps26000000000102", "type": "function", "z": TAB, "name": "Dashboard: trạng thái MQTT",
             "func": r'''// Tuần 10: chỉ báo kết nối MQTT trên Dashboard
//  - msg.status : node "Nhận từ ESP32" đổi trạng thái (connected / connecting / disconnected)
//  - bản tin MQTT bất kỳ : Node-RED đang nhận được từ broker => chắc chắn đã kết nối
const cur = flow.get("mqttConn") || {};
let state;
if (msg.status) {
    const t = String(msg.status.text || "");
    state = /\.connected$/.test(t) ? "connected" : (/connecting/.test(t) ? "connecting" : "disconnected");
} else {
    if (cur.state === "connected") return null;      // đã biết là kết nối: không làm gì (tránh cập nhật Dashboard liên tục)
    state = "connected";
}
flow.set("mqttConn", { state, at: Date.now() });
node.status({ fill: state === "connected" ? "green" : (state === "connecting" ? "yellow" : "red"), shape: "dot", text: state });
return { kind: "changed" };''',
             "outputs": 1, "timeout": 0, "noerr": 0, "initialize": "", "finalize": "", "libs": [],
             "x": x + 40, "y": y + 80, "wires": [[dash["id"]]]})
mqin["wires"][0].append("ps26000000000102")   # chỉ THÊM 1 dây ra, giữ nguyên các dây cũ
cm = by["ps26000000000029"]
cm["name"] = "⑤ TẦNG 4 – DASHBOARD (Tuần 10: Smart Misting System): http://localhost:1880/dashboard/phunsuong"

json.dump(flow, open(dst, "w", encoding="utf-8"), ensure_ascii=False, indent=4)
print("ok", len(flow), "nodes ->", dst)
