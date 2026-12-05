<template>
  <div class="sm" :class="{ offline: !online }">
    <!-- ================= KHU VỰC 1: HEADER ================= -->
    <header class="hdr">
      <div class="brand">
        <div class="logo" aria-hidden="true">
          <svg viewBox="0 0 48 48"><path d="M24 6c7 9 12 15.5 12 22a12 12 0 0 1-24 0c0-6.5 5-13 12-22z" fill="#38bdf8"/><path d="M17 29a7 7 0 0 0 7 7" stroke="#fff" stroke-width="2.6" fill="none" stroke-linecap="round"/><path d="M9 40c5-6 10-6 15 0s10 6 15 0" stroke="#4ade80" stroke-width="2.6" fill="none" stroke-linecap="round"/></svg>
        </div>
        <div class="brand-txt">
          <h1>SMART MISTING SYSTEM</h1>
          <p>Dàn phun sương làm mát sân vườn · Đề tài 26 · {{ s.base || 'phunsuong07/nhom07/garden01' }}</p>
        </div>
      </div>
      <div class="hdr-status">
        <div class="hs" :class="mqttCls">
          <span class="dot"></span>
          <div><small>MQTT Broker</small><b>{{ mqttText }}</b></div>
        </div>
        <div class="hs" :class="online ? 'ok' : 'bad'">
          <span class="dot"></span>
          <div><small>ESP32</small><b>{{ online ? 'Online' : 'Offline' }}</b></div>
        </div>
        <div class="hs" :class="mode === 'AUTO' ? 'ok' : (mode === 'MANUAL' ? 'warn' : 'idle')">
          <span class="dot"></span>
          <div><small>Chế độ</small><b>{{ mode || '—' }}</b></div>
        </div>
        <div class="hs time">
          <div><small>Cập nhật gần nhất</small><b>{{ lastUpd }}</b><em>{{ lastAgo }}</em></div>
        </div>
      </div>
    </header>

    <!-- Cảnh báo đang hiệu lực -->
    <div v-if="!online && hasData" class="banner bad">
      <b>ESP32 mất kết nối.</b> Số liệu bên dưới là giá trị cuối cùng nhận lúc {{ lastUpd }} – không phải số liệu hiện tại. Lệnh điều khiển tạm khóa.
    </div>
    <div v-if="!hasData" class="banner idle">Đang chờ dữ liệu đầu tiên từ ESP32 qua MQTT…</div>
    <div v-if="alerts.length" class="alerts">
      <div v-for="a in alerts" :key="a.code" class="al" :class="a.level">
        <span class="lv">{{ lvName(a.level) }}</span>
        <b>{{ alertTitle(a.code) }}</b>
        <span class="am">{{ a.msg }}</span>
        <em v-if="a.acked" class="ackd">✓ {{ a.ackBy }} đã xác nhận</em>
        <em v-else-if="a.level === 'critical' && a.reminders" class="ackd w">đã nhắc {{ a.reminders }}/{{ cfgv.remindMax }}</em>
      </div>
      <button v-if="unacked" class="btn sm-btn outline-bad" @click="cmd('ack')">Đã biết – dừng nhắc lại ({{ unacked }})</button>
    </div>

    <!-- ================= KHU VỰC 2: TỔNG QUAN (KPI) ================= -->
    <div class="sec-title"><span>01</span>Tổng quan hệ thống</div>
    <section class="kpis">
      <div class="kpi">
        <div class="k-head"><span class="ic warm"><svg viewBox="0 0 24 24"><path d="M10 13.5V5a2 2 0 1 1 4 0v8.5a4 4 0 1 1-4 0z" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="12" cy="17" r="2" fill="currentColor"/></svg></span><div><small>TEMPERATURE</small><span>Nhiệt độ</span></div></div>
        <div class="k-body">
          <div class="k-val"><b>{{ fmt(tel.temp, 1) }}</b><i>°C</i></div>
          <svg class="gauge" viewBox="0 0 100 64"><path :d="arc(0, 1)" class="g-bg"/><path :d="arc(0, frac(tel.temp, 0, 50))" class="g-fg" :class="tempSt.c"/><line v-bind="tick(frac(cfgv.tempOn, 0, 50))" class="g-tk"/><text x="50" y="58" class="g-lb">0–50 °C</text></svg>
        </div>
        <span class="badge" :class="tempSt.c">{{ tempSt.t }}</span>
      </div>
      <div class="kpi">
        <div class="k-head"><span class="ic blue"><svg viewBox="0 0 24 24"><path d="M12 3c4 5 7 8.6 7 12a7 7 0 0 1-14 0c0-3.4 3-7 7-12z" fill="none" stroke="currentColor" stroke-width="2"/></svg></span><div><small>HUMIDITY</small><span>Độ ẩm không khí</span></div></div>
        <div class="k-body">
          <div class="k-val"><b>{{ fmt(tel.hum, 0) }}</b><i>%</i></div>
          <svg class="gauge" viewBox="0 0 100 64"><path :d="arc(0, 1)" class="g-bg"/><path :d="arc(0, frac(tel.hum, 0, 100))" class="g-fg" :class="humSt.c"/><line v-bind="tick(frac(cfgv.humOn, 0, 100))" class="g-tk"/><text x="50" y="58" class="g-lb">0–100 %</text></svg>
        </div>
        <span class="badge" :class="humSt.c">{{ humSt.t }}</span>
      </div>
      <div class="kpi">
        <div class="k-head"><span class="ic water"><svg viewBox="0 0 24 24"><rect x="5" y="4" width="14" height="16" rx="2.5" fill="none" stroke="currentColor" stroke-width="2"/><path d="M5 13c2.3-1.4 4.7-1.4 7 0s4.7 1.4 7 0V18a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2z" fill="currentColor" opacity=".35"/></svg></span><div><small>WATER LEVEL</small><span>Mực nước bồn</span></div></div>
        <div class="k-body">
          <div class="k-val"><b>{{ tel.levelOk === false ? '—' : fmt(tel.level, 0) }}</b><i>%</i></div>
          <div class="vbar"><i :style="{ height: levelPct + '%' }" :class="lvlSt.c"></i></div>
        </div>
        <span class="badge" :class="lvlSt.c">{{ lvlSt.t }}</span>
      </div>
      <div class="kpi">
        <div class="k-head"><span class="ic" :class="tel.raining ? 'blue' : 'sun'"><svg viewBox="0 0 24 24"><path d="M7 15a4 4 0 0 1-.4-8A5.5 5.5 0 0 1 17 8.5a3.3 3.3 0 0 1 0 6.5z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/><path v-if="tel.raining" d="M9 18l-1 2.5M13 18l-1 2.5M17 18l-1 2.5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg></span><div><small>RAIN STATUS</small><span>Cảm biến mưa</span></div></div>
        <div class="k-body col">
          <div class="k-val txt"><b>{{ !hasData ? '—' : (tel.raining ? 'CÓ MƯA' : 'KHÔNG MƯA') }}</b></div>
          <div class="k-side">Tín hiệu AO = {{ tel.rainAo ?? '—' }}</div>
        </div>
        <span class="badge" :class="rainSt.c">{{ rainSt.t }}</span>
      </div>
      <div class="kpi">
        <div class="k-head"><span class="ic" :class="pumpOn ? 'green' : 'gray'"><svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="8" fill="none" stroke="currentColor" stroke-width="2"/><path d="M12 12l0-5M12 12l4.3 2.5M12 12l-4.3 2.5" stroke="currentColor" stroke-width="2" stroke-linecap="round" :class="{ spin: pumpOn }"/></svg></span><div><small>PUMP STATUS</small><span>Bơm phun sương</span></div></div>
        <div class="k-body col">
          <div class="k-val txt"><b :class="pumpOn ? 't-ok' : ''">{{ !hasData ? '—' : (pumpOn ? 'ĐANG CHẠY' : 'ĐANG TẮT') }}</b></div>
          <div class="k-side">{{ stateShort || '—' }}</div>
        </div>
        <span class="badge" :class="pumpSt.c">{{ pumpSt.t }}</span>
      </div>
      <div class="kpi">
        <div class="k-head"><span class="ic" :class="fillOn ? 'water' : 'gray'"><svg viewBox="0 0 24 24"><path d="M3 12h5M16 12h5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/><path d="M8 8l8 8V8l-8 8z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/><path d="M12 12V5M9 5h6" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg></span><div><small>VALVE STATUS</small><span>Van cấp nước V2</span></div></div>
        <div class="k-body col">
          <div class="k-val txt"><b :class="fillOn ? 't-water' : ''">{{ !hasData ? '—' : (fillOn ? 'ĐANG MỞ' : 'ĐANG ĐÓNG') }}</b></div>
          <div class="k-side">nước máy → bồn chứa</div>
        </div>
        <span class="badge" :class="valveSt.c">{{ valveSt.t }}</span>
      </div>
    </section>

    <div class="grid">
      <!-- ================= KHU VỰC 3: GIÁM SÁT MÔI TRƯỜNG ================= -->
      <section class="card charts">
        <div class="c-head">
          <div><small>ENVIRONMENT MONITORING</small><h3>Giám sát môi trường theo thời gian</h3></div>
          <div class="seg-s">
            <button v-for="r in [10, 30, 60]" :key="r" :class="{ act: range === r }" @click="range = r">{{ r }} phút</button>
          </div>
        </div>
        <div class="ch-list" ref="chl">
        <div v-for="c in charts" :key="c.key" class="chart">
          <div class="ch-top">
            <span class="ch-name"><i :style="{ background: c.color }"></i>{{ c.title }}</span>
            <span class="ch-now">{{ c.now }}</span>
          </div>
          <svg class="ch-svg" @mousemove="hoverAt($event, c.key)" @mouseleave="hover = null">
            <g class="grid-y"><g v-for="t in c.yt" :key="t.v"><line :x1="PL" :x2="CW - PR" :y1="t.y" :y2="t.y"/><text :x="PL - 6" :y="t.y + 3">{{ t.v }}</text></g></g>
            <g class="grid-x"><text v-for="t in xTicks" :key="t.x" :x="t.x" :y="CH - 4">{{ t.l }}</text></g>
            <g v-for="th in c.thr" :key="th.v" class="thr"><line :x1="PL" :x2="CW - PR" :y1="th.y" :y2="th.y" :stroke="th.color"/><text :x="CW - PR - 4" :y="th.y - 3" :fill="th.color">{{ th.l }}</text></g>
            <polyline v-for="(sg, i) in c.segs" :key="i" :points="sg" fill="none" :stroke="c.color" stroke-width="2" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>
            <text v-if="!c.segs.length" :x="(CW + PL) / 2" :y="CH / 2" class="empty">Chưa có dữ liệu trong {{ range }} phút qua</text>
            <g v-if="hover && hover.key === c.key && c.hp" class="hov">
              <line :x1="c.hp.x" :x2="c.hp.x" :y1="PT" :y2="CH - PB"/>
              <circle :cx="c.hp.x" :cy="c.hp.y" r="3.5" :fill="c.color"/>
              <rect :x="c.hp.tx" :y="PT" width="118" height="20" rx="4"/>
              <text :x="c.hp.tx + 6" :y="PT + 14">{{ c.hp.label }}</text>
            </g>
          </svg>
        </div>
        </div>
      </section>

      <!-- ================= KHU VỰC 4: QUẢN LÝ BỒN NƯỚC ================= -->
      <section class="card tankc">
        <div class="c-head"><div><small>WATER TANK</small><h3>Quản lý bồn nước</h3></div><span class="badge" :class="lvlSt.c">{{ lvlSt.t }}</span></div>
        <div class="tank-row">
          <svg viewBox="0 0 200 270" class="tank-svg">
            <!-- ống cấp + van V2 -->
            <path d="M10 22H96V40" class="pipe" :class="{ flow: fillOn }"/>
            <g transform="translate(46 22)">
              <path d="M-11 -8L11 8V-8L-11 8z" :class="fillOn ? 'valve-on' : 'valve-off'"/>
            </g>
            <text x="46" y="12" class="v-lb">V2 {{ fillOn ? 'MỞ' : 'ĐÓNG' }}</text>
            <!-- thân bồn -->
            <rect x="40" y="40" width="112" height="200" rx="12" class="tank-body"/>
            <clipPath id="tclip"><rect x="42" y="42" width="108" height="196" rx="10"/></clipPath>
            <rect x="42" :y="42 + 196 * (1 - levelPct / 100)" width="108" :height="196 * levelPct / 100" :class="'water ' + lvlSt.c" clip-path="url(#tclip)"/>
            <g v-for="m in tankMarks" :key="m.v">
              <line x1="40" x2="160" :y1="42 + 196 * (1 - m.v / 100)" :y2="42 + 196 * (1 - m.v / 100)" class="mk" :class="m.c"/>
              <text x="164" :y="45 + 196 * (1 - m.v / 100) + m.dy" class="mk-t" :class="m.c">{{ m.v }}%</text>
            </g>
            <text x="96" y="148" class="t-big">{{ tel.levelOk === false ? '—' : fmt(tel.level, 0) }}%</text>
            <!-- ống ra bơm -->
            <path d="M96 240V256H190" class="pipe" :class="{ flow: pumpOn }"/>
            <circle cx="150" cy="256" r="9" :class="pumpOn ? 'pump-on' : 'pump-off'"/>
            <text x="150" y="268" class="v-lb">bơm</text>
          </svg>
          <ul class="thr-list">
            <li :class="{ hit: levelPct >= 95 }"><b class="c-bad">95 %</b><span>Chặn van cấp – chống tràn (R4)</span></li>
            <li :class="{ hit: levelPct >= 90 && levelPct < 95 }"><b class="c-ok">90 %</b><span>Đóng van cấp – đủ nước (R3)</span></li>
            <li :class="{ hit: levelPct < 30 && levelPct >= 20 }"><b class="c-warn">30 %</b><span>Mở van cấp tự động (R3)</span></li>
            <li :class="{ hit: levelPct < 20 && levelPct >= 10 }"><b class="c-warn">20 %</b><span>Dưới mức này không phun (R1)</span></li>
            <li :class="{ hit: levelPct < 10 }"><b class="c-bad">10 %</b><span>Khóa bơm – chống chạy khô (R4)</span></li>
          </ul>
        </div>
        <div v-if="hasData && tel.levelOk !== false && levelPct < 30" class="note-box" :class="levelPct < 10 ? 'bad' : 'warn'">
          {{ levelPct < 10 ? 'Mực nước rất thấp – ESP32 đã khóa bơm, đang chờ châm nước.' : 'Mực nước thấp – van cấp V2 sẽ tự mở để châm bồn đến 90 %.' }}
        </div>
        <div v-if="tel.levelOk === false" class="note-box bad">Cảm biến mực nước lỗi – ESP32 dừng bơm và van cấp để an toàn.</div>
        <div class="tank-facts">
          <div><small>Khoảng cách đo (HC-SR04)</small><b>{{ tel.levelOk === false ? 'lỗi' : fmt(tel.dist, 1) + ' cm' }}</b></div>
          <div><small>Dải đo hợp lệ</small><b>20 – 100 cm</b></div>
          <div><small>Bơm phun</small><b :class="pumpOn ? 't-ok' : ''">{{ pumpOn ? 'ĐANG CHẠY' : 'TẮT' }}</b></div>
          <div><small>Cập nhật</small><b>{{ lastUpd }}</b></div>
        </div>
        <div class="valve-row">
          <span>Van cấp V2: <b :class="fillOn ? 't-water' : ''">{{ fillOn ? 'ĐANG MỞ' : 'ĐANG ĐÓNG' }}</b></span>
          <span v-if="st.fillLock" class="badge bad">E1: đã khóa châm bồn</span>
          <span v-else-if="st.fillFails" class="badge warn">E1: cấp nước hỏng {{ st.fillFails }}/{{ cfgv.fillMaxTries }}</span>
          <button v-if="st.fillLock || st.fillFails" class="btn sm-btn outline" @click="ask('fillreset')" :disabled="!online || busy">Mở khóa châm bồn</button>
        </div>
      </section>

      <!-- ================= KHU VỰC 5: ĐIỀU KHIỂN ================= -->
      <section class="card ctrl">
        <div class="c-head"><div><small>SYSTEM CONTROL</small><h3>Điều khiển hệ thống</h3></div>
          <button class="btn link" @click="cmd('status')" :disabled="!online || busy">↻ Hỏi lại trạng thái</button></div>
        <div v-if="!online" class="note-box bad">ESP32 offline – các nút điều khiển bị khóa, lệnh sẽ không tới thiết bị.</div>
        <div class="ctl-grid">
          <div class="ctl">
            <div class="ctl-h"><b>Chế độ vận hành</b><span v-if="mode === 'MANUAL'" class="hold">{{ modeNote }}</span></div>
            <div class="seg2">
              <button class="sg" :class="mode === 'AUTO' ? 'on ok' : ''" aria-label="AUTO" @click="ask('mode', 'auto')" :disabled="!online || busy || mode === 'AUTO' || autoBlocked"><i>{{ mode === 'AUTO' ? '✓' : (autoBlocked ? '🔒' : '') }}</i>AUTO</button>
              <button class="sg" :class="mode === 'MANUAL' ? 'on warn' : ''" aria-label="MANUAL" @click="ask('mode', 'manual')" :disabled="!online || busy || mode === 'MANUAL'"><i>{{ mode === 'MANUAL' ? '✓' : '' }}</i>MANUAL</button>
            </div>
          </div>
          <div class="ctl">
            <div class="ctl-h"><b>Phun sương (bơm)</b></div>
            <div class="seg2">
              <button class="sg" :class="pumpOn ? 'on ok' : ''" aria-label="Bật phun" @click="ask('spray', 'on')" :disabled="!online || busy || pumpOn || onBlocked"><i>{{ pumpOn ? '✓' : (onBlocked ? '🔒' : '') }}</i>BẬT</button>
              <button class="sg" :class="!pumpOn ? 'on off' : ''" aria-label="Tắt phun" @click="ask('spray', 'off')" :disabled="!online || busy || !pumpOn"><i>{{ !pumpOn ? '✓' : '' }}</i>TẮT</button>
            </div>
            <p v-if="onBlocked" class="why">{{ onBlockedWhy }}</p>
          </div>
          <div class="ctl">
            <div class="ctl-h"><b>Van cấp V2</b></div>
            <div class="seg2">
              <button class="sg" :class="fillOn ? 'on water' : ''" aria-label="Mở van cấp" @click="ask('fill', 'on')" :disabled="!online || busy || fillOn || tooFull"><i>{{ fillOn ? '✓' : (tooFull ? '🔒' : '') }}</i>MỞ</button>
              <button class="sg" :class="!fillOn ? 'on off' : ''" aria-label="Đóng van cấp" @click="ask('fill', 'off')" :disabled="!online || busy || !fillOn"><i>{{ !fillOn ? '✓' : '' }}</i>ĐÓNG</button>
            </div>
            <p v-if="tooFull" class="why">{{ tooFullWhy }} (R4)</p>
          </div>
        </div>

        <div class="ackp">
          <div class="ack-h"><b>Phản hồi từ ESP32 (ACK)</b></div>
          <div v-if="waiting" class="ack-now pend"><span class="spin-c"></span><div><b>Đang chờ ESP32 xác nhận…</b><span>{{ cmdName(waiting.cmd, waiting.value) }} · {{ Math.max(0, Math.round((nowS - waiting.at) / 1000)) }} s</span></div></div>
          <div v-else-if="ackLast" class="ack-now" :class="ackLast.ok ? 'ok' : 'bad'">
            <span class="ack-ic">{{ ackLast.ok ? '✓' : '✕' }}</span>
            <div><b>{{ ackLast.title || (ackLast.ok ? 'ESP32 đã thực hiện' : 'ESP32 từ chối') }}</b><span>{{ ackLast.msg }}</span>
              <em>{{ cmdName(ackLast.cmd, ackLast.value) }} · {{ srcLabel(ackLast.source) }}{{ ackLast.latencyMs != null ? ' · ' + ackLast.latencyMs + ' ms' : '' }} · {{ hhmmss(ackLast.at) }}</em></div>
          </div>
          <div v-else class="ack-now idle"><span class="ack-ic">·</span><div><b>Chưa có lệnh nào</b></div></div>
          <ul class="ack-list">
            <li v-for="(e, i) in cmdLog" :key="i" :class="e.level">
              <time>{{ (e.time || '').slice(11) }}</time><span class="t">{{ typeName(e.type) }}</span><span class="m">{{ e.msg }}</span><span class="s">{{ srcLabel(e.source) }}</span>
            </li>
          </ul>
          <div class="stats">Lệnh gửi <b>{{ cs.sent || 0 }}</b> · thực hiện <b>{{ cs.ok || 0 }}</b> · từ chối <b>{{ cs.rejected || 0 }}</b> · quá hạn <b :class="{ hot: cs.timeout }">{{ cs.timeout || 0 }}</b> · chặn khi offline <b :class="{ hot: cs.blocked }">{{ cs.blocked || 0 }}</b><template v-if="rttP95 != null"> · khứ hồi p95 <b>{{ rttP95 }} ms</b></template></div>
        </div>
      </section>

      <!-- ================= KHU VỰC 7: QUẢN LÝ TỰ ĐỘNG ================= -->
      <section class="card auto">
        <div class="c-head"><div><small>AUTOMATION</small><h3>Quản lý tự động</h3></div></div>
        <div class="ar">
          <span class="ar-ic">R5</span>
          <div class="ar-b"><b>Lịch hoạt động {{ hh(cfgv.startH) }} – {{ hh(cfgv.endH) }}</b></div>
          <span class="badge" :class="s.phase === 'night' ? 'warn' : 'ok'">{{ s.phase === 'night' ? 'Ngoài giờ' : 'Trong giờ' }}</span>
        </div>
        <div class="ar">
          <span class="ar-ic">R6</span>
          <div class="ar-b"><b>Giới hạn thời gian phun trong ngày</b>
            <div class="pbar"><i :style="{ width: dailyPct + '%' }" :class="dailyCls"></i></div>
            <span>{{ fmtDur(daily.spraySec || 0) }} / {{ fmtDur(daily.limit || 0) }} · {{ daily.cycles || 0 }} đợt</span></div>
          <span class="badge" :class="dailyCls">{{ daily.limitHit ? 'Đã đạt hạn mức' : Math.round(dailyPct) + ' %' }}</span>
        </div>
        <div class="ar">
          <span class="ar-ic">R3</span>
          <div class="ar-b"><b>Tự động châm nước</b></div>
          <span class="badge" :class="fillAutoSt.c">{{ fillAutoSt.t }}</span>
        </div>
        <div class="ar">
          <span class="ar-ic">R4</span>
          <div class="ar-b"><b>Bảo vệ bơm</b></div>
          <span class="badge" :class="protSt.c">{{ protSt.t }}</span>
        </div>
        <div class="ar">
          <span class="ar-ic">R2</span>
          <div class="ar-b"><b>Khóa phun khi mưa</b></div>
          <span class="badge" :class="rainSt.c">{{ rainSt.t }}</span>
        </div>
        <div class="mini">
          <span :class="{ on: curLevel }">R9 mức phun: <b>{{ curLevel ? 'M' + curLevel : '—' }}</b></span>
          <span :class="{ warn: st.sprayLim }">R10 tiết kiệm nước: <b>{{ st.sprayLim ? 'đang áp dụng' : 'không' }}</b></span>
          <span :class="{ bad: s.leakAlert }">R8 rò rỉ: <b>{{ s.leakAlert ? 'NGHI RÒ RỈ' : 'bình thường' }}</b></span>
          <span :class="{ bad: s.stuckAlert }">E2 van kẹt: <b>{{ s.stuckAlert ? 'NGHI KẸT' : 'bình thường' }}</b></span>
        </div>
      </section>

      <!-- ================= KHU VỰC 6: NHẬT KÝ SỰ KIỆN ================= -->
      <section class="card logc">
        <div class="c-head"><div><small>EVENT LOG</small><h3>Nhật ký sự kiện</h3></div>
          <div class="seg-s">
            <button v-for="f in ['ALL', 'INFO', 'WARNING', 'CRITICAL']" :key="f" :class="{ act: lf === f }" @click="lf = f">{{ f === 'ALL' ? 'Tất cả' : f }} <i>{{ logCount(f) }}</i></button>
          </div>
        </div>
        <div class="tbl-w">
          <table class="tbl">
            <thead><tr><th style="width:150px">Thời gian</th><th style="width:150px">Loại sự kiện</th><th>Nội dung</th><th style="width:100px">Nguồn</th><th style="width:110px">Mức độ</th></tr></thead>
            <tbody>
              <tr v-for="(e, i) in logView" :key="i" :class="e.level">
                <td class="tm">{{ e.time }}</td>
                <td>{{ typeName(e.type) }}</td>
                <td>{{ e.msg }}</td>
                <td class="src">{{ srcLabel(e.source) }}</td>
                <td><span class="lvl" :class="e.level">{{ (e.level || 'info').toUpperCase() }}</span></td>
              </tr>
              <tr v-if="!logView.length"><td colspan="5" class="empty-row">Chưa có sự kiện</td></tr>
            </tbody>
          </table>
        </div>
        <p class="foot-note"><a href="/phunsuong/log" target="_blank">Xem toàn bộ nhật ký</a></p>
      </section>
    </div>

    <!-- Hộp xác nhận thao tác -->
    <div v-if="confirmBox" class="modal-bg" @click.self="confirmBox = null">
      <div class="modal">
        <h4>{{ confirmBox.title }}</h4>
        <p>{{ confirmBox.text }}</p>
        <div class="m-btns">
          <button class="btn sec" @click="confirmBox = null">Hủy</button>
          <button class="btn pri" @click="doConfirm">Xác nhận gửi lệnh</button>
        </div>
      </div>
    </div>

    <transition name="fade">
      <div v-if="toast" class="toast" :class="toast.ok ? 'ok' : 'bad'">
        <b>{{ toast.title || (toast.ok ? 'ESP32 đã thực hiện' : 'ESP32 từ chối') }}</b><span>{{ toast.msg }}</span>
      </div>
    </transition>
  </div>
</template>

<script>
export default {
  data () {
    return { snap: null, rxAt: 0, skew: 0, nowC: Date.now(), toast: null, busy: false, waiting: null,
      lastAckAt: 0, mountedAt: Date.now(), range: 10, hover: null, lf: 'ALL', confirmBox: null,
      CW: 640, CH: 150, PL: 40, PR: 12, PT: 10, PB: 22 }
  },
  watch: { msg: function (m) { this.take(m) } },
  mounted () {
    this.take(this.msg)
    this.timer = setInterval(() => { this.nowC = Date.now() }, 1000)
    // biểu đồ vẽ theo đúng số pixel của khung (không kéo giãn chữ)
    const fit = () => { const el = this.$refs.chl; if (el && el.clientWidth) this.CW = Math.max(320, Math.round(el.clientWidth)) }
    this.$nextTick(fit)
    if (window.ResizeObserver) { this.ro = new ResizeObserver(fit); this.$nextTick(() => this.$refs.chl && this.ro.observe(this.$refs.chl)) }
  },
  unmounted () { clearInterval(this.timer); if (this.ro) this.ro.disconnect() },
  computed: {
    s () { return this.snap || {} },
    nowS () { return this.nowC + this.skew },
    tel () { return this.s.tel || {} },
    st () { return this.s.state || {} },
    daily () { return this.s.daily || {} },
    cs () { return this.s.cmdStats || {} },
    cfgv () { return this.s.cfg || { tempOn: 32, tempOff: 30, humOn: 60, humOff: 70, startH: 8, endH: 18, levels: [], remindMax: 3, manSprayMaxS: 60, fillMaxTries: 3 } },
    hasData () { return !!this.tel.ts },
    online () { return !!this.s.online },
    mode () { return this.st.mode },
    pumpOn () { return !!this.st.pump },
    fillOn () { return !!this.st.fill },
    alerts () { return this.s.alerts || [] },
    unacked () { return this.alerts.filter(a => !a.acked).length },
    logs () { return this.s.log || [] },
    cmdLog () { return (this.s.cmdLog || []).slice(0, 5) },
    ackLast () { return this.s.lastAck },
    rttP95 () { const r = (this.s.e2e && this.s.e2e.rtt) || {}; return r.p95 ?? null },
    mqttCls () {
      const m = this.s.mqtt
      if (m && m.state) return m.state === 'connected' ? 'ok' : (m.state === 'connecting' ? 'warn' : 'bad')
      return this.hasData && this.nowS - this.tel.ts < 30000 ? 'ok' : 'idle'
    },
    mqttText () { return { ok: 'Đã kết nối', warn: 'Đang kết nối…', bad: 'Mất kết nối', idle: 'Chưa rõ' }[this.mqttCls] },
    lastUpd () { return this.tel.ts ? this.hhmmss(this.tel.ts) : '—' },
    lastAgo () {
      if (!this.tel.ts) return 'chưa có dữ liệu'
      const sec = Math.max(0, Math.round((this.nowS - this.tel.ts) / 1000))
      return sec < 2 ? 'vừa xong' : (sec < 120 ? sec + ' giây trước' : Math.round(sec / 60) + ' phút trước')
    },
    levelPct () { const v = Number(this.tel.level); return isFinite(v) ? Math.max(0, Math.min(100, v)) : 0 },
    tempSt () {
      const t = Number(this.tel.temp)
      if (!this.hasData) return { c: 'idle', t: 'Chờ dữ liệu' }
      if (this.tel.dhtOk === false || !isFinite(t)) return { c: 'bad', t: 'Lỗi DHT22' }
      if (t >= 38) return { c: 'bad', t: 'Rất nóng · mức 3' }
      if (t >= this.cfgv.tempOn) return { c: 'warn', t: 'Nóng · ≥ ' + this.cfgv.tempOn + ' °C' }
      return { c: 'ok', t: 'Bình thường' }
    },
    humSt () {
      const h = Number(this.tel.hum)
      if (!this.hasData) return { c: 'idle', t: 'Chờ dữ liệu' }
      if (this.tel.dhtOk === false || !isFinite(h)) return { c: 'bad', t: 'Lỗi DHT22' }
      if (h < this.cfgv.humOn) return { c: 'warn', t: 'Khô · < ' + this.cfgv.humOn + ' %' }
      return { c: 'ok', t: 'Bình thường' }
    },
    lvlSt () {
      const v = this.levelPct
      if (!this.hasData) return { c: 'idle', t: 'Chờ dữ liệu' }
      if (this.tel.levelOk === false) return { c: 'bad', t: 'Cảm biến lỗi' }
      if (v < 10) return { c: 'bad', t: 'Bồn cạn – khóa bơm' }
      if (v < 30) return { c: 'warn', t: 'Mực nước thấp' }
      if (v >= 95) return { c: 'bad', t: 'Sắp tràn' }
      if (v >= 90) return { c: 'ok', t: 'Bồn đầy' }
      return { c: 'ok', t: 'Đủ nước' }
    },
    rainSt () {
      if (!this.hasData) return { c: 'idle', t: 'Chờ dữ liệu' }
      if (this.tel.raining) return { c: 'warn', t: 'Đang mưa – khóa phun' }
      if (this.st.rainLockS > 0) return { c: 'warn', t: 'Khóa sau mưa ' + this.fmtDur(this.st.rainLockS) }
      if (this.st.rainSensorOk === false) return { c: 'warn', t: 'Cảm biến mưa lệch' }
      return { c: 'ok', t: 'Không khóa' }
    },
    rainLockText () {
      if (this.tel.raining) return 'Cảm biến báo mưa: ESP32 dừng phun ngay (R2)'
      if (this.st.rainLockS > 0) return 'Vừa tạnh mưa: còn khóa thêm ' + this.fmtDur(this.st.rainLockS)
      if (this.st.rainSensorOk === false) return 'DO và AO báo trái nhau – tạm coi là mưa (E3)'
      return 'Có mưa → dừng ngay, tạnh vẫn khóa thêm một lúc'
    },
    pumpSt () {
      if (!this.hasData) return { c: 'idle', t: 'Chờ dữ liệu' }
      if (this.pumpOn) return { c: 'ok', t: 'Đang hoạt động' }
      if (this.levelPct < 10 || this.tel.levelOk === false || this.pumpLocked) return { c: 'bad', t: 'Đang khóa (R4)' }
      if (this.st.state === 'FAULT') return { c: 'bad', t: 'Dừng an toàn' }
      return { c: 'idle', t: 'Sẵn sàng' }
    },
    valveSt () {
      if (!this.hasData) return { c: 'idle', t: 'Chờ dữ liệu' }
      if (this.st.fillLock) return { c: 'bad', t: 'Khóa châm (E1)' }
      if (this.fillOn) return { c: 'water', t: 'Đang châm bồn' }
      if (this.levelPct >= 95) return { c: 'warn', t: 'Chặn – sắp tràn' }
      return { c: 'idle', t: 'Đóng' }
    },
    fillAutoSt () {
      if (!this.hasData) return { c: 'idle', t: 'Chờ dữ liệu' }
      if (this.st.fillLock) return { c: 'bad', t: 'Đã khóa (E1)' }
      if (this.st.fillFails) return { c: 'warn', t: 'Lỗi ' + this.st.fillFails + '/' + this.cfgv.fillMaxTries }
      if (this.fillOn) return { c: 'water', t: 'Đang châm' }
      return { c: 'ok', t: 'Đang chờ' }
    },
    protSt () {
      if (!this.hasData) return { c: 'idle', t: 'Chờ dữ liệu' }
      if (this.tel.levelOk === false) return { c: 'bad', t: 'Cảm biến lỗi' }
      if (this.levelPct < 10 || this.alerts.some(a => a.code === 'TANK_DRY')) return { c: 'bad', t: 'Đang khóa bơm' }
      if (this.levelPct >= 95) return { c: 'warn', t: 'Chặn van cấp' }
      return { c: 'ok', t: 'Sẵn sàng' }
    },
    onBlocked () { return this.noWater || !!this.daily.limitHit },
    onBlockedWhy () { return this.noWater ? this.noWaterWhy + ' (R4)' : 'Đã đạt hạn mức phun hôm nay (R6)' },
    autoBlocked () { return !!this.daily.limitHit },
    modeNote () {
      if (this.st.hold) return this.daily.limitHit ? 'Giữ do hạn mức R6' : (this.s.phase === 'night' ? 'Giữ do ngoài giờ R5' : 'Đang giữ')
      return this.manualLeft > 0 ? 'Về AUTO sau ' + this.fmtDur(this.manualLeft) : ''
    },
    pumpLocked () { return this.alerts.some(a => a.code === 'TANK_DRY') },
    noWater () { return this.tel.levelOk === false || (this.hasData && this.levelPct < 10) || this.pumpLocked },
    noWaterWhy () { return this.tel.levelOk === false ? 'cảm biến mực nước lỗi' : (this.levelPct < 10 ? 'bồn dưới 10 %' : 'ESP32 đang khóa bơm, mở lại khi bồn ≥ 20 %') },
    tooFull () { return this.tel.levelOk === false || (this.hasData && this.levelPct >= 95) },
    tooFullWhy () { return this.tel.levelOk === false ? 'cảm biến mực nước lỗi' : 'bồn từ 95 % – sắp tràn' },
    curLevel () { return (this.st.state === 'SPRAYING' || this.st.state === 'PAUSE') ? this.st.sprayLv : 0 },
    stateShort () {
      if (!this.hasData) return ''
      const m = { IDLE: 'chờ điều kiện phun', SPRAYING: 'đang phun', PAUSE: 'nghỉ giữa đợt', RAIN_LOCK: 'khóa do mưa', FAULT: 'dừng an toàn (R4)' }[this.st.state] || ''
      return (this.curLevel ? 'mức ' + this.curLevel + ' · ' : '') + m
    },
    manualLeft () {
      const base = Number(this.st.manualLeftS)
      if (!isFinite(base) || base < 0) return 0
      return Math.max(0, base - Math.round((this.nowS - (this.st.ts || this.nowS)) / 1000))
    },
    dailyPct () { const l = this.daily.limit || 1; return Math.min(100, (this.daily.spraySec || 0) / l * 100) },
    dailyCls () { return this.daily.limitHit ? 'bad' : (this.dailyPct >= 80 ? 'warn' : 'ok') },
    tankMarks () {
      return [{ v: 95, c: 'bad', dy: -4 }, { v: 90, c: 'ok', dy: 6 }, { v: 30, c: 'warn', dy: -4 }, { v: 20, c: 'warn', dy: 4 }, { v: 10, c: 'bad', dy: 6 }]
    },
    logView () { return this.lf === 'ALL' ? this.logs : this.logs.filter(e => (e.level || 'info').toUpperCase() === this.lf) },
    // ---- biểu đồ ----
    t1 () { return this.nowS },
    t0 () { return this.nowS - this.range * 60000 },
    xTicks () {
      const out = [], n = 5
      for (let i = 0; i <= n; i++) {
        const t = this.t0 + (this.t1 - this.t0) * i / n
        out.push({ x: this.xOf(t), l: this.hhmm(t) })
      }
      return out
    },
    charts () {
      const pts = (this.s.hist || []).filter(p => p.t >= this.t0)
      const cfg = this.cfgv
      const defs = [
        { key: 'temp', title: 'Nhiệt độ (°C)', color: '#ea7a0c', unit: '°C', d: 1,
          thr: [{ v: cfg.tempOn, l: 'bật phun ' + cfg.tempOn + ' °C', color: '#dc2626' }, { v: cfg.tempOff, l: 'tắt ' + cfg.tempOff + ' °C', color: '#64748b' }] },
        { key: 'hum', title: 'Độ ẩm (%)', color: '#2563eb', unit: '%', d: 0, lo: 0, hi: 100,
          thr: [{ v: cfg.humOn, l: 'bật phun < ' + cfg.humOn + ' %', color: '#dc2626' }, { v: cfg.humOff, l: 'tắt ≥ ' + cfg.humOff + ' %', color: '#64748b' }] },
        { key: 'level', title: 'Mực nước bồn (%)', color: '#0ea5e9', unit: '%', d: 0, lo: 0, hi: 100,
          thr: [{ v: 90, l: 'đóng van 90 %', color: '#16a34a' }, { v: 30, l: 'mở van 30 %', color: '#ea7a0c' }, { v: 10, l: 'khóa bơm 10 %', color: '#dc2626' }] }
      ]
      return defs.map(c => {
        const vals = pts.filter(p => typeof p[c.key] === 'number')
        let lo = c.lo, hi = c.hi, step = 25
        if (lo === undefined) {
          const vs = vals.map(p => p[c.key]).concat(c.thr.map(t => t.v))
          const mn = Math.min(...vs) - 1, mx = Math.max(...vs) + 1
          step = [1, 2, 5, 10, 20].find(k => (mx - mn) / k <= 5) || 20
          lo = Math.floor(mn / step) * step; hi = Math.ceil(mx / step) * step
        }
        const yOf = v => this.PT + (1 - (v - lo) / (hi - lo)) * (this.CH - this.PT - this.PB)
        const segs = []; let cur = []; let prev = null
        for (const p of vals) {
          if (prev && p.t - prev.t > 20000) { if (cur.length > 1) segs.push(cur.join(' ')); cur = [] }
          cur.push(this.xOf(p.t).toFixed(1) + ',' + yOf(p[c.key]).toFixed(1)); prev = p
        }
        if (cur.length > 1) segs.push(cur.join(' '))
        const yt = []
        for (let v = lo; v <= hi + 1e-9; v += step) yt.push({ v: Math.round(v * 10) / 10, y: yOf(v) })
        const thr = c.thr.filter(t => t.v >= lo && t.v <= hi).map(t => Object.assign({ y: yOf(t.v) }, t))
        const last = vals.length ? vals[vals.length - 1][c.key] : null
        let hp = null
        if (this.hover && this.hover.key === c.key && vals.length) {
          let best = vals[0]
          for (const p of vals) if (Math.abs(p.t - this.hover.t) < Math.abs(best.t - this.hover.t)) best = p
          const x = this.xOf(best.t)
          hp = { x, y: yOf(best[c.key]), tx: x + 126 > this.CW ? x - 124 : x + 6,
            label: this.hhmmss(best.t) + '  ' + this.fmt(best[c.key], c.d) + ' ' + c.unit }
        }
        return { key: c.key, title: c.title, color: c.color, segs, yt, thr, hp,
          now: last === null ? '—' : this.fmt(last, c.d) + ' ' + c.unit }
      })
    }
  },
  methods: {
    take (m) {
      if (!m || !m.payload || m.payload.kind !== 'snapshot') return
      this.snap = m.payload
      if (m.payload.serverNow) this.skew = m.payload.serverNow - Date.now()
      const a = m.payload.lastAck
      if (a && a.at && a.at > this.lastAckAt) {
        this.lastAckAt = a.at
        if (this.waiting && a.at >= this.waiting.at - 1000) { this.waiting = null; this.busy = false }
        if (a.at > this.mountedAt - 2000 + this.skew) this.showToast(a)
      }
    },
    showToast (a) {
      this.toast = a
      clearTimeout(this.toastTimer)
      this.toastTimer = setTimeout(() => { this.toast = null }, 5000)
    },
    ask (c, v) {
      const sp = this.fmtDur(this.cfgv.manSprayMaxS)
      const T = {
        'mode:auto': ['Chuyển sang AUTO?', 'ESP32 sẽ tự quyết định phun theo nhiệt độ, độ ẩm, mưa và mức nước.'],
        'mode:manual': ['Chuyển sang MANUAL?', 'ESP32 ngừng tự phun và chỉ chạy theo lệnh tay. Sẽ tự về AUTO khi hết hạn (R11).'],
        'spray:on': ['Bật phun sương?', 'ESP32 chuyển sang MANUAL và bật bơm, tự tắt sau ' + sp + ' (R11). ESP32 vẫn từ chối nếu bồn cạn (R4).'],
        'pump:on': ['Bật bơm trực tiếp?', 'Bơm chạy ngay, tự tắt sau ' + sp + ' (R11). ESP32 vẫn từ chối nếu bồn cạn (R4).'],
        'fill:on': ['Mở van cấp nước V2?', 'Nước máy chảy vào bồn. ESP32 tự đóng van khi bồn đạt 95 % (R4).'],
        'fillreset:undefined': ['Mở khóa châm bồn?', 'Chỉ làm khi đã kiểm tra nguồn nước máy (E1).']
      }[c + ':' + v]
      if (T && c === 'mode' && v === 'auto' && this.s.phase === 'night') T[1] = 'Đang ngoài giờ (R5): AUTO chỉ giữ 30 phút, sau đó Node-RED đưa về MANUAL.'
      if (T) { this.confirmBox = { title: T[0], text: T[1], c, v }; return }
      this.cmd(c, v)
    },
    doConfirm () { const b = this.confirmBox; this.confirmBox = null; this.cmd(b.c, b.v) },
    cmd (c, v) {
      if (c !== 'ack') {
        this.busy = true
        this.waiting = { cmd: c, value: v, at: this.nowS }
        clearTimeout(this.busyTimer)
        this.busyTimer = setTimeout(() => { this.busy = false; this.waiting = null }, 13000)
      }
      this.send({ payload: v === undefined ? { cmd: c } : { cmd: c, value: v } })
    },
    xOf (t) { return this.PL + (t - this.t0) / (this.t1 - this.t0) * (this.CW - this.PL - this.PR) },
    hoverAt (ev, key) {
      const r = ev.currentTarget.getBoundingClientRect()
      const x = ev.clientX - r.left
      const t = this.t0 + (x - this.PL) / (this.CW - this.PL - this.PR) * (this.t1 - this.t0)
      this.hover = { key, t }
    },
    frac (v, lo, hi) { const n = Number(v); if (!isFinite(n)) return 0; return Math.max(0, Math.min(1, (n - lo) / (hi - lo))) },
    pol (f, r) { const a = (-210 + 240 * f) * Math.PI / 180; return [50 + r * Math.cos(a), 46 + r * Math.sin(a)] },
    arc (f0, f1) {
      if (f1 <= f0) return ''
      const [x0, y0] = this.pol(f0, 36), [x1, y1] = this.pol(f1, 36)
      return `M${x0.toFixed(2)} ${y0.toFixed(2)}A36 36 0 ${(f1 - f0) * 240 > 180 ? 1 : 0} 1 ${x1.toFixed(2)} ${y1.toFixed(2)}`
    },
    tick (f) { const [x0, y0] = this.pol(f, 29), [x1, y1] = this.pol(f, 43); return { x1: x0, y1: y0, x2: x1, y2: y1 } },
    fmt (v, d) {
      const n = Number(v)
      if (v === null || v === undefined || !isFinite(n)) return '—'
      return n.toLocaleString('vi-VN', { minimumFractionDigits: d, maximumFractionDigits: d })
    },
    fmtDur (sec) {
      sec = Math.round(Number(sec) || 0)
      if (sec < 60) return sec + ' s'
      const m = Math.floor(sec / 60), r = sec % 60
      return m + ' ph' + (r ? ' ' + r + ' s' : '')
    },
    hh (h) { return String(h ?? 0).padStart(2, '0') + ':00' },
    hhmm (t) { return new Date(t).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit' }) },
    hhmmss (t) { return new Date(t).toLocaleTimeString('vi-VN', { hour: '2-digit', minute: '2-digit', second: '2-digit' }) },
    lvName (l) { return { critical: 'CRITICAL', warning: 'WARNING', info: 'INFO' }[l] || 'INFO' },
    logCount (f) { return f === 'ALL' ? this.logs.length : this.logs.filter(e => (e.level || 'info').toUpperCase() === f).length },
    cmdName (c, v) {
      const n = { mode: 'Chế độ', spray: 'Phun', pump: 'Bơm', fill: 'Van cấp', status: 'Hỏi trạng thái', fillreset: 'Mở khóa châm bồn', ack: 'Xác nhận cảnh báo' }[c] || c
      return v === undefined || v === '' || v === null ? n : n + ' = ' + String(v).toUpperCase()
    },
    typeName (t) {
      return { ALERT: 'Cảnh báo', ALERT_CLEAR: 'Hết cảnh báo', STATE: 'Trạng thái phun', RULE: 'Luật tự động', NET: 'Kết nối',
        CMD: 'Gửi lệnh', ACK: 'Phản hồi lệnh', CMD_TIMEOUT: 'Lệnh quá hạn', CMD_BLOCKED: 'Lệnh bị chặn', EVENT: 'Sự kiện',
        SYNC: 'Đồng bộ', REPORT: 'Báo cáo', ACTUATOR: 'Bơm / van', REMIND: 'Nhắc cảnh báo', SECURITY: 'Bảo mật' }[t] || t || ''
    },
    alertTitle (c) {
      return ({ LEAK: 'Nghi rò rỉ', DEVICE_SILENT: 'Mất tín hiệu', DEVICE_OFFLINE: 'ESP32 offline', DAILY_LIMIT: 'Hết hạn mức phun',
        RAIN: 'Có mưa', TANK_DRY: 'Bồn cạn', OVERFLOW: 'Bồn sắp tràn', DHT_FAULT: 'Lỗi DHT22', LEVEL_FAULT: 'Lỗi cảm biến mực nước',
        FILL_NO_FLOW: 'Không lên nước', FILL_LOCK: 'Khóa châm bồn', RAIN_SENSOR: 'Cảm biến mưa lệch', VALVE_STUCK: 'Van cấp kẹt mở' })[c] || c
    },
    srcLabel (s) {
      return ({ device: 'ESP32', 'node-red': 'Node-RED', dashboard: 'Dashboard', telegram: 'Telegram', manual: 'Inject',
        R5: 'Luật R5', R6: 'Luật R6', R13: 'Luật R13', sync: 'SYNC' })[s] || s || ''
    }
  }
}
</script>

<style scoped>
.sm { --navy:#0b1f3a; --navy2:#16305a; --bg:#eef2f7; --card:#fff; --line:#e2e8f0; --ink:#0f172a; --mut:#64748b;
  --ok:#16a34a; --okbg:#dcfce7; --warn:#ea7a0c; --warnbg:#ffedd5; --bad:#dc2626; --badbg:#fee2e2; --water:#0284c7; --waterbg:#e0f2fe;
  font-family: Inter, "Segoe UI", Roboto, system-ui, -apple-system, Arial, sans-serif; color: var(--ink); background: var(--bg);
  min-height: 100vh; padding: 0 0 32px; box-sizing: border-box; font-size: 14px; }
.sm * { box-sizing: border-box; }
code { font-family: ui-monospace, Consolas, monospace; font-size: 12px; background: #f1f5f9; padding: 1px 5px; border-radius: 4px; }
/* ---------- header ---------- */
.hdr { background: linear-gradient(90deg, var(--navy), var(--navy2)); color: #fff; padding: 16px 24px; display: flex;
  justify-content: space-between; align-items: center; gap: 16px; flex-wrap: wrap; box-shadow: 0 2px 10px rgba(11,31,58,.35); }
.brand { display: flex; align-items: center; gap: 14px; }
.logo { width: 50px; height: 50px; border-radius: 12px; background: rgba(255,255,255,.08); border: 1px solid rgba(255,255,255,.15); display: grid; place-items: center; }
.logo svg { width: 36px; height: 36px; }
.brand h1 { margin: 0; font-size: 21px; letter-spacing: .08em; font-weight: 800; }
.brand p { margin: 3px 0 0; font-size: 12.5px; color: #a9bad3; }
.hdr-status { display: flex; gap: 10px; flex-wrap: wrap; }
.hs { display: flex; align-items: center; gap: 9px; background: rgba(255,255,255,.07); border: 1px solid rgba(255,255,255,.14);
  border-radius: 10px; padding: 7px 13px; min-width: 128px; }
.hs small { display: block; font-size: 10.5px; color: #a9bad3; text-transform: uppercase; letter-spacing: .06em; }
.hs b { font-size: 14px; }
.hs em { display: block; font-style: normal; font-size: 11px; color: #a9bad3; }
.hs .dot { width: 10px; height: 10px; border-radius: 50%; background: #94a3b8; flex: none; }
.hs.ok .dot { background: #22c55e; box-shadow: 0 0 0 4px rgba(34,197,94,.22); }
.hs.warn .dot { background: #fb923c; box-shadow: 0 0 0 4px rgba(251,146,60,.22); }
.hs.bad .dot { background: #ef4444; box-shadow: 0 0 0 4px rgba(239,68,68,.25); animation: blink 1.2s infinite; }
.hs.bad { border-color: rgba(239,68,68,.6); background: rgba(239,68,68,.14); }
@keyframes blink { 50% { opacity: .35 } }
/* ---------- banners ---------- */
.banner { margin: 14px 24px 0; padding: 11px 16px; border-radius: 10px; font-size: 14px; }
.banner.bad { background: var(--badbg); color: #991b1b; border: 1px solid #fecaca; }
.banner.idle { background: #f1f5f9; color: var(--mut); border: 1px solid var(--line); }
.alerts { margin: 14px 24px 0; display: flex; flex-direction: column; gap: 6px; }
.al { display: flex; align-items: baseline; gap: 10px; padding: 9px 14px; border-radius: 10px; border: 1px solid; background: #fff; border-left-width: 5px; }
.al.critical { border-color: #fecaca; border-left-color: var(--bad); }
.al.warning { border-color: #fed7aa; border-left-color: var(--warn); }
.al.info { border-color: #bfdbfe; border-left-color: #3b82f6; }
.al .lv { font-size: 10.5px; font-weight: 800; letter-spacing: .05em; padding: 2px 7px; border-radius: 5px; }
.al.critical .lv { background: var(--badbg); color: var(--bad); }
.al.warning .lv { background: var(--warnbg); color: #c2410c; }
.al.info .lv { background: #dbeafe; color: #1d4ed8; }
.al .am { color: #334155; }
.ackd { margin-left: auto; font-style: normal; font-size: 12px; color: var(--ok); font-weight: 600; white-space: nowrap; }
.ackd.w { color: #c2410c; }
/* ---------- sections ---------- */
.sec-title { margin: 20px 24px 10px; font-size: 13px; font-weight: 700; color: var(--mut); text-transform: uppercase; letter-spacing: .08em; display: flex; align-items: center; gap: 8px; }
.sec-title span { background: var(--navy); color: #fff; border-radius: 5px; padding: 1px 6px; font-size: 11px; }
.kpis { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 14px; padding: 0 24px; }
.kpi { background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 14px 16px; display: flex; flex-direction: column; gap: 10px;
  box-shadow: 0 1px 2px rgba(15,23,42,.04); }
.k-head { display: flex; align-items: center; gap: 10px; }
.k-head small { display: block; font-size: 10.5px; font-weight: 800; letter-spacing: .08em; color: var(--navy2); }
.k-head span { font-size: 12.5px; color: var(--mut); }
.ic { width: 36px; height: 36px; border-radius: 10px; display: grid; place-items: center; flex: none; background: #f1f5f9; color: var(--mut); }
.ic svg { width: 22px; height: 22px; }
.ic.warm { background: var(--warnbg); color: var(--warn); }
.ic.blue { background: #dbeafe; color: #2563eb; }
.ic.water { background: var(--waterbg); color: var(--water); }
.ic.sun { background: #fef9c3; color: #ca8a04; }
.ic.green { background: var(--okbg); color: var(--ok); }
.spin { transform-origin: 12px 12px; animation: rot 1.2s linear infinite; }
@keyframes rot { to { transform: rotate(360deg) } }
.k-body { display: flex; align-items: flex-end; justify-content: space-between; gap: 6px; min-height: 52px; }
.k-val b { font-size: 34px; font-weight: 800; line-height: 1; letter-spacing: -.02em; font-variant-numeric: tabular-nums; }
.k-val i { font-style: normal; font-size: 15px; color: var(--mut); margin-left: 3px; font-weight: 600; }
.k-val.txt b { font-size: 20px; letter-spacing: .01em; white-space: nowrap; }
.k-body.col { flex-direction: column; align-items: flex-start; justify-content: flex-end; gap: 4px; }
.k-body.col .k-side { text-align: left; }
.k-side { font-size: 12px; color: var(--mut); text-align: right; }
.t-ok { color: var(--ok); } .t-water { color: var(--water); }
.offline .k-val b { color: #94a3b8; }
.gauge { width: 76px; height: 50px; flex: none; }
.g-bg { fill: none; stroke: #e2e8f0; stroke-width: 7; stroke-linecap: round; }
.g-fg { fill: none; stroke-width: 7; stroke-linecap: round; stroke: var(--ok); }
.g-fg.warn { stroke: var(--warn); } .g-fg.bad { stroke: var(--bad); } .g-fg.idle { stroke: #cbd5e1; }
.g-tk { stroke: var(--navy); stroke-width: 2; }
.g-lb { font-size: 9px; fill: var(--mut); text-anchor: middle; }
.vbar { width: 18px; height: 52px; border-radius: 6px; background: #e2e8f0; position: relative; overflow: hidden; flex: none; }
.vbar i { position: absolute; left: 0; right: 0; bottom: 0; background: var(--water); transition: height .6s; }
.vbar i.warn { background: var(--warn); } .vbar i.bad { background: var(--bad); }
.badge { display: inline-block; align-self: flex-start; font-size: 12px; font-weight: 700; padding: 3px 9px; border-radius: 999px; white-space: nowrap; }
.badge.ok { background: var(--okbg); color: #15803d; }
.badge.warn { background: var(--warnbg); color: #c2410c; }
.badge.bad { background: var(--badbg); color: #b91c1c; }
.badge.water { background: var(--waterbg); color: var(--water); }
.badge.idle { background: #f1f5f9; color: var(--mut); }
/* ---------- grid ---------- */
.grid { display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); gap: 14px; padding: 14px 24px 0; grid-auto-flow: row dense; }
.card { background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 16px 18px; box-shadow: 0 1px 2px rgba(15,23,42,.04); min-width: 0; }
.charts { grid-column: span 8; } .tankc { grid-column: span 4; }
.ctrl { grid-column: span 7; } .auto { grid-column: span 5; } .logc { grid-column: span 12; }
.c-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 10px; margin-bottom: 12px; flex-wrap: wrap; }
.c-head small { font-size: 10.5px; font-weight: 800; letter-spacing: .08em; color: var(--navy2); }
.c-head h3 { margin: 2px 0 0; font-size: 17px; font-weight: 700; }
.seg-s { display: inline-flex; background: #f1f5f9; border-radius: 9px; padding: 3px; gap: 2px; }
.seg-s button { border: 0; background: transparent; padding: 5px 11px; border-radius: 7px; font-size: 12.5px; font-weight: 600; color: var(--mut); cursor: pointer; }
.seg-s button.act { background: var(--navy); color: #fff; }
.seg-s i { font-style: normal; opacity: .7; margin-left: 3px; }
.foot-note { font-size: 12px; color: var(--mut); margin: 10px 0 0; }
.foot-note a { color: #2563eb; }
/* charts */
.chart { border-top: 1px solid var(--line); padding-top: 8px; margin-top: 6px; }
.ch-list .chart:first-child { border-top: 0; margin-top: 0; }
.ch-top { display: flex; justify-content: space-between; font-size: 13px; }
.ch-name { font-weight: 700; display: inline-flex; align-items: center; gap: 7px; }
.ch-name i { width: 12px; height: 4px; border-radius: 2px; display: inline-block; }
.ch-now { font-weight: 800; font-variant-numeric: tabular-nums; }
.ch-svg { width: 100%; height: 150px; display: block; cursor: crosshair; }
.grid-y line { stroke: #eef2f7; stroke-width: 1; }
.grid-y text, .grid-x text { font-size: 10px; fill: #94a3b8; text-anchor: end; }
.grid-x text { text-anchor: middle; }
.thr line { stroke-dasharray: 4 4; stroke-width: 1; opacity: .8; }
.thr text { font-size: 9.5px; text-anchor: end; font-weight: 600; }
.empty { font-size: 12px; fill: #94a3b8; text-anchor: middle; }
.hov line { stroke: #94a3b8; stroke-dasharray: 2 2; }
.hov rect { fill: var(--navy); opacity: .92; }
.hov text { fill: #fff; font-size: 10.5px; font-weight: 600; }
/* tank */
.tank-row { display: flex; gap: 12px; align-items: center; }
.tank-svg { width: 200px; flex: none; }
.tank-body { fill: #f8fafc; stroke: #334155; stroke-width: 3; }
.water { fill: #38bdf8; transition: y .6s, height .6s; } .water.warn { fill: #fb923c; } .water.bad { fill: #f87171; } .water.idle { fill: #cbd5e1; }
.mk { stroke-dasharray: 3 3; stroke-width: 1.2; } .mk.ok { stroke: var(--ok); } .mk.warn { stroke: var(--warn); } .mk.bad { stroke: var(--bad); }
.mk-t { font-size: 10.5px; font-weight: 700; } .mk-t.ok { fill: var(--ok); } .mk-t.warn { fill: var(--warn); } .mk-t.bad { fill: var(--bad); }
.t-big { font-size: 30px; font-weight: 800; text-anchor: middle; fill: var(--navy); }
.pipe { fill: none; stroke: #94a3b8; stroke-width: 7; stroke-linecap: round; stroke-linejoin: round; }
.pipe.flow { stroke: #38bdf8; stroke-dasharray: 10 6; animation: flow 1s linear infinite; }
@keyframes flow { to { stroke-dashoffset: -32 } }
.valve-on { fill: var(--ok); stroke: #14532d; stroke-width: 1.5; } .valve-off { fill: #cbd5e1; stroke: #475569; stroke-width: 1.5; }
.pump-on { fill: var(--ok); } .pump-off { fill: #cbd5e1; }
.v-lb { font-size: 10px; text-anchor: middle; fill: var(--mut); font-weight: 700; }
.thr-list { list-style: none; margin: 0; padding: 0; flex: 1; display: flex; flex-direction: column; gap: 6px; min-width: 0; }
.thr-list li { display: flex; gap: 8px; align-items: baseline; font-size: 12.5px; padding: 5px 8px; border-radius: 8px; color: var(--mut); }
.thr-list li b { width: 42px; flex: none; }
.thr-list li.hit { background: #f1f5f9; color: var(--ink); font-weight: 600; }
.c-ok { color: var(--ok); } .c-warn { color: var(--warn); } .c-bad { color: var(--bad); }
.note-box { margin-top: 10px; padding: 9px 12px; border-radius: 9px; font-size: 13px; font-weight: 600; }
.note-box.warn { background: var(--warnbg); color: #9a3412; } .note-box.bad { background: var(--badbg); color: #991b1b; }
.tank-facts { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-top: 12px; }
.tank-facts div { background: #f8fafc; border: 1px solid var(--line); border-radius: 9px; padding: 8px 10px; }
.tank-facts small { display: block; font-size: 11px; color: var(--mut); }
.tank-facts b { font-size: 14px; font-variant-numeric: tabular-nums; }
.valve-row { margin-top: 12px; display: flex; align-items: center; gap: 10px; flex-wrap: wrap; font-size: 13px; padding-top: 10px; border-top: 1px solid var(--line); }
/* control */
.ctl-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin-top: 4px; }
.ctl { border: 1px solid var(--line); border-radius: 12px; padding: 12px 14px; background: #fbfcfe; }
.ctl-h b { display: block; font-size: 14px; }
.ctl-h span { font-size: 12px; color: var(--mut); }
.now { font-size: 12.5px; color: var(--mut); margin: 8px 0 10px; display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.now em { font-style: normal; font-size: 12px; }
.btns { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.btn { border: 1px solid transparent; border-radius: 9px; padding: 9px 12px; font-size: 13.5px; font-weight: 700; cursor: pointer; transition: .15s; }
.btn.pri { background: var(--navy); color: #fff; }
.btn.pri:hover:not(:disabled) { background: var(--navy2); }
.btn.sec { background: #fff; color: var(--navy); border-color: #cbd5e1; }
.btn.sec:hover:not(:disabled) { border-color: var(--navy); }
.btn.cur { background: var(--okbg); color: #15803d; border-color: #86efac; }
.btn:disabled { opacity: .45; cursor: not-allowed; }
.btn.cur:disabled { opacity: 1; }
.btn.link { background: none; border: 0; color: #2563eb; padding: 4px 0; font-weight: 600; }
.sm-btn { padding: 6px 12px; font-size: 12.5px; }
.btn.outline { background: #fff; border-color: #cbd5e1; color: var(--navy); }
.btn.outline-bad { background: #fff; border-color: #fecaca; color: #b91c1c; align-self: flex-start; }
.why { margin: 7px 0 0; font-size: 12px; color: #b91c1c; }
.ctl-h { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 6px 8px; margin-bottom: 10px; min-height: 22px; }
.ctl-h .hold { font-size: 11.5px; font-weight: 700; color: #9a3412; background: #ffedd5; border-radius: 999px; padding: 2px 9px; white-space: nowrap; }
.seg2 { display: grid; grid-template-columns: 1fr 1fr; gap: 4px; background: #e8edf4; border-radius: 11px; padding: 4px; }
.sg { display: flex; align-items: center; justify-content: center; gap: 6px; border: 0; border-radius: 8px; padding: 10px 8px; font-size: 14px; font-weight: 800; letter-spacing: .03em; color: #64748b; background: transparent; cursor: pointer; transition: .15s; }
.sg i { font-style: normal; font-size: 13px; min-width: 0; }
.sg:hover:not(:disabled) { background: #fff; color: var(--navy); box-shadow: 0 1px 2px rgba(15,23,42,.12); }
.sg:disabled { cursor: not-allowed; }
.sg:disabled:not(.on) { color: #a3aebd; }
.sg.on { color: #fff; box-shadow: 0 1px 3px rgba(15,23,42,.25); }
.sg.on.ok { background: #16a34a; } .sg.on.warn { background: #ea7a0c; } .sg.on.water { background: #0284c7; } .sg.on.off { background: #475569; }
.offline .sg.on { filter: grayscale(.6); }
.ackp { margin-top: 14px; border-top: 1px solid var(--line); padding-top: 12px; }
.ack-h b { font-size: 14px; display: block; } .ack-h span { font-size: 12px; color: var(--mut); }
.ack-now { display: flex; gap: 12px; align-items: flex-start; margin-top: 10px; padding: 11px 13px; border-radius: 10px; border: 1px solid var(--line); }
.ack-now b { display: block; font-size: 13.5px; } .ack-now span { display: block; font-size: 13px; color: #334155; }
.ack-now em { display: block; font-style: normal; font-size: 11.5px; color: var(--mut); margin-top: 2px; }
.ack-now.ok { background: #f0fdf4; border-color: #bbf7d0; } .ack-now.bad { background: #fef2f2; border-color: #fecaca; }
.ack-now.pend { background: #eff6ff; border-color: #bfdbfe; } .ack-now.idle { background: #f8fafc; }
.ack-ic { width: 26px; height: 26px; border-radius: 50%; display: grid; place-items: center; font-weight: 800; flex: none; background: #e2e8f0; color: var(--mut); }
.ack-now.ok .ack-ic { background: var(--ok); color: #fff; } .ack-now.bad .ack-ic { background: var(--bad); color: #fff; }
.spin-c { width: 22px; height: 22px; border-radius: 50%; border: 3px solid #bfdbfe; border-top-color: #2563eb; animation: rot .9s linear infinite; flex: none; }
.ack-list { list-style: none; padding: 0; margin: 10px 0 0; }
.ack-list li { display: grid; grid-template-columns: 64px 110px 1fr 76px; gap: 8px; font-size: 12px; padding: 5px 4px; border-bottom: 1px dashed var(--line); color: #334155; }
.ack-list li time { color: var(--mut); font-variant-numeric: tabular-nums; }
.ack-list li .t { font-weight: 700; } .ack-list li.warning .t { color: #c2410c; } .ack-list li.critical .t { color: var(--bad); }
.ack-list li .s { color: var(--mut); text-align: right; }
.ack-list li .m { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.stats { margin-top: 10px; font-size: 12px; color: var(--mut); }
.stats b { color: var(--ink); } .stats b.hot { color: var(--bad); }
/* automation */
.ar { display: flex; align-items: center; gap: 12px; padding: 11px 0; border-bottom: 1px solid var(--line); }
.ar-ic { width: 38px; height: 38px; border-radius: 10px; background: #e8eefb; color: var(--navy); font-weight: 800; font-size: 12.5px; display: grid; place-items: center; flex: none; }
.ar-b { flex: 1; min-width: 0; } .ar-b b { display: block; font-size: 13.5px; } .ar-b span { font-size: 12px; color: var(--mut); }
.ar .badge { align-self: center; }
.pbar { height: 8px; background: #e2e8f0; border-radius: 5px; overflow: hidden; margin: 5px 0 4px; }
.pbar i { display: block; height: 100%; background: var(--ok); }
.pbar i.warn { background: var(--warn); } .pbar i.bad { background: var(--bad); }
.mini { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 12px; }
.mini span { font-size: 12px; padding: 4px 9px; border-radius: 7px; background: #f1f5f9; color: var(--mut); }
.mini span.on { background: var(--okbg); color: #15803d; } .mini span.warn { background: var(--warnbg); color: #c2410c; } .mini span.bad { background: var(--badbg); color: #b91c1c; }
/* log */
.tbl-w { max-height: 380px; overflow: auto; border: 1px solid var(--line); border-radius: 10px; }
.tbl { width: 100%; border-collapse: collapse; font-size: 13px; }
.tbl th { position: sticky; top: 0; background: #f8fafc; text-align: left; font-size: 11.5px; text-transform: uppercase; letter-spacing: .05em; color: var(--mut); padding: 9px 12px; border-bottom: 1px solid var(--line); z-index: 1; }
.tbl td { padding: 8px 12px; border-bottom: 1px solid #f1f5f9; vertical-align: top; }
.tbl tr.critical td { background: #fff7f7; } .tbl tr.warning td { background: #fffaf3; }
.tbl td.tm { font-variant-numeric: tabular-nums; color: var(--mut); white-space: nowrap; }
.tbl td.src { color: var(--mut); }
.lvl { font-size: 11px; font-weight: 800; padding: 2px 8px; border-radius: 5px; letter-spacing: .04em; background: #dbeafe; color: #1d4ed8; }
.lvl.warning { background: var(--warnbg); color: #c2410c; } .lvl.critical { background: var(--badbg); color: #b91c1c; }
.empty-row { text-align: center; color: var(--mut); padding: 18px; }
/* modal + toast */
.modal-bg { position: fixed; inset: 0; background: rgba(11,31,58,.45); display: grid; place-items: center; z-index: 50; }
.modal { background: #fff; border-radius: 14px; padding: 20px 22px; width: min(420px, 92vw); box-shadow: 0 20px 50px rgba(0,0,0,.25); }
.modal h4 { margin: 0 0 8px; font-size: 17px; } .modal p { margin: 0 0 16px; color: #334155; font-size: 14px; line-height: 1.5; }
.m-btns { display: flex; justify-content: flex-end; gap: 8px; }
.toast { position: fixed; right: 20px; bottom: 20px; z-index: 60; max-width: 380px; padding: 12px 16px; border-radius: 12px; color: #fff; box-shadow: 0 10px 30px rgba(0,0,0,.2); }
.toast b { display: block; } .toast span { font-size: 13px; }
.toast.ok { background: #15803d; } .toast.bad { background: #b91c1c; }
.fade-enter-active, .fade-leave-active { transition: opacity .3s; } .fade-enter-from, .fade-leave-to { opacity: 0; }
/* ---------- responsive: tablet & nhỏ ---------- */
@media (max-width: 1360px) { .kpis { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
@media (max-width: 1180px) {
  .charts, .ctrl, .logc { grid-column: span 12; } .tankc, .auto { grid-column: span 6; }
}
@media (max-width: 900px) { .tankc, .auto { grid-column: span 12; } .tbl { min-width: 760px; } }
@media (max-width: 760px) {
  .kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); padding: 0 12px; } .grid { padding: 12px 12px 0; }
  .tankc, .auto { grid-column: span 12; } .ctl-grid { grid-template-columns: 1fr; }
  .hdr { padding: 14px 12px; } .banner, .alerts, .sec-title { margin-left: 12px; margin-right: 12px; }
}
</style>
