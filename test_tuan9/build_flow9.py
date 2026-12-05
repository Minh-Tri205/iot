#!/usr/bin/env python3
"""Dựng flow Node-RED Tuần 9 từ flow Tuần 8: đối chiếu cảnh báo với danh sách trong bản tin state (firmware V5.2).
Dùng: python3 build_flow9.py <flow tuần 8> <flow tuần 9 đầu ra>"""
import json, sys

SRC, DST = sys.argv[1], sys.argv[2]
flow = json.load(open(SRC, encoding="utf-8"))
by_name = {n.get("name"): n for n in flow if n.get("name")}
by_id = {n["id"]: n for n in flow}
Z, LOG = "ps26000000000001", "ps2600000000001e"

tab = by_id[Z]
tab["label"] = "Phun sương – Tuần 9 (bản kiểm thử hệ thống)"
tab["info"] = tab["info"].replace("(firmware V5.1). Tuần 8:", "(firmware V5.2). Tuần 9: đối chiếu cảnh báo với state.alerts. Tuần 8:")

cls = by_name["Phân loại bản tin"]
cls["wires"][1].append("ps26000000000090")   # state -> đối chiếu cảnh báo

flow.append({"id": "ps26000000000090", "type": "function", "z": Z, "name": "Đối chiếu cảnh báo với ESP32",
             "outputs": 1, "timeout": 0, "noerr": 0, "initialize": "", "finalize": "", "libs": [],
             "x": 640, "y": 390, "wires": [[LOG]],
             "func": r'''// Tuần 9: ESP32 V5.2 gửi kèm state danh sách cảnh báo đang hiệu lực (state retained + gửi lại mỗi 30 s).
// Event ALERT / ALERT_CLEAR chỉ đi một lần lúc đổi trạng thái: mất nếu lúc đó ESP32 mất mạng, và Node-RED
// khởi động lại thì quên hết. Đối chiếu để bổ sung cảnh báo bị lỡ và xóa cảnh báo đã hết.
// Chỉ đụng tới mã cảnh báo do ESP32 sinh ra; LEAK, VALVE_STUCK, DAILY_LIMIT, DEVICE_* là của Node-RED.
// Chờ 1,5 s rồi mới đối chiếu: event ALERT đi trước state nhưng trong Node-RED nhánh state chạy xong sớm hơn,
// đối chiếu ngay sẽ ghi trùng cảnh báo vừa tới. Có state mới trong lúc chờ thì chỉ đối chiếu bản mới nhất.
const s = msg.payload || {};
if (!Array.isArray(s.alerts)) return null;   // firmware cũ (V5.1 trở về trước) không có trường này
context.set("latest", s.alerts);
clearTimeout(context.get("timer"));
context.set("timer", setTimeout(() => { context.set("timer", null); reconcile(context.get("latest")); }, 1500));
return null;

function reconcile(alerts) {
    const DEVICE = { RAIN: "warning", TANK_DRY: "critical", OVERFLOW: "warning", DHT_FAULT: "critical",
        LEVEL_FAULT: "critical", FILL_NO_FLOW: "warning", FILL_LOCK: "critical", RAIN_SENSOR: "warning" };
    const names = flow.get("alertNames") || {};
    const act = flow.get("activeAlerts") || {};
    const now = new Set(alerts);
    const out = [];
    for (const code of Object.keys(DEVICE)) {
        const on = now.has(code), known = !!act[code];
        if (on && !known) out.push({ payload: { type: "ALERT", code, level: DEVICE[code], source: "device",
            msg: `${names[code] || code} – đang hiệu lực trên ESP32 (đối chiếu trạng thái, có thể đã xảy ra lúc mất kết nối)` } });
        if (!on && known) out.push({ payload: { type: "ALERT_CLEAR", code, level: "info", source: "device",
            msg: `Hết ${(names[code] || code).toLowerCase()} (đối chiếu trạng thái ESP32)` } });
    }
    if (out.length) node.status({ fill: "yellow", shape: "dot", text: `${new Date().toLocaleTimeString("vi-VN")} sửa ${out.length} cảnh báo` });
    else node.status({ fill: "green", shape: "dot", text: `khớp (${alerts.length} cảnh báo)` });
    if (out.length) node.send([out]);
}'''})
flow.append({"id": "ps26000000000091", "type": "comment", "z": Z,
              "name": "⑨ TUẦN 9 – Đối chiếu cảnh báo: state.alerts (V5.2) ↔ cảnh báo đang hiệu lực trên Node-RED",
              "info": "Bổ sung cảnh báo xảy ra lúc mất kết nối và khôi phục danh sách cảnh báo sau khi Node-RED khởi động lại.",
              "x": 420, "y": 1960, "wires": []})

json.dump(flow, open(DST, "w", encoding="utf-8"), ensure_ascii=False, indent=4)
print("Đã ghi", DST, "–", len(flow), "node")
