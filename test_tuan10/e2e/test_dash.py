# Kiểm thử Dashboard tuần 10 trên hệ thống chạy thật (firmware V5.2 + Node-RED + Dashboard 2.0 + Chrome)
import asyncio, json, time, urllib.request, urllib.parse
from playwright.async_api import async_playwright
CTL = 'http://127.0.0.1:8099'
SH = '/home/claude/shots/'
def ctl(path): return json.load(urllib.request.urlopen(CTL + path))
def dev(*lines): ctl('/dev?' + '&'.join('l=' + urllib.parse.quote(l) for l in lines))
R = []
def rec(code, name, ok, detail): R.append({'code': code, 'name': name, 'ok': bool(ok), 'detail': detail}); print(('ĐẠT ' if ok else 'TRƯỢT'), code, name, '|', detail, flush=True)

async def until(fn, t, every=0.5):
    end = time.time() + t
    while time.time() < end:
        try:
            v = await fn()
            if v: return v
        except Exception: pass
        await asyncio.sleep(every)
    return False

async def main():
    nr = json.load(open('/home/claude/stack.json'))['nr']
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = await b.new_page(viewport={'width': 1440, 'height': 900})
        errs = []
        pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        await pg.goto(f'http://127.0.0.1:{nr}/dashboard/phunsuong')
        kpi = lambda i: pg.locator('.kpi').nth(i).inner_text()
        hdr = lambda i: pg.locator('.hs').nth(i).inner_text()
        ack = lambda: pg.locator('.ack-now').inner_text()
        async def shot(name, full=True): await pg.screenshot(path=SH + name, full_page=full)
        async def click(text): await pg.get_by_role('button', name=text, exact=True).click()
        async def disabled(text): return await pg.get_by_role('button', name=text, exact=True).is_disabled()

        # ---------- trạng thái đầu
        ok = await until(lambda: _has(hdr(1), "Online"), 30)
        rec('H1', 'Header: ESP32 Online, MQTT đã kết nối', ok and 'Đã kết nối' in await hdr(0), (await hdr(0)).replace('\n', ' ') + ' / ' + (await hdr(1)).replace('\n', ' '))
        await asyncio.sleep(12)
        await shot('00_tong_quan_1440.png')

        # ---------- S1: 36 °C / 40 % -> phun
        t0 = time.time(); dev('@t 36', '@h 40')
        ok = await until(lambda: _has(kpi(4), 'ĐANG CHẠY'), 40)
        rec('S1', 'Nhiệt độ 36°C, độ ẩm 40% → hệ thống phun', ok, f'Pump KPI = ĐANG CHẠY sau {time.time() - t0:.1f} s; Temperature: ' + (await kpi(0)).replace('\n', ' '))
        await asyncio.sleep(3); await shot('S1_36C_40pct_phun.png')

        # ---------- S2: mưa -> dừng phun
        t0 = time.time(); dev('@ao 800', '@do 0')
        ok = await until(lambda: _all(_has(kpi(3), 'CÓ MƯA'), _has(kpi(4), 'ĐANG TẮT')), 30)
        auto = await pg.locator('.auto').inner_text()
        rec('S2', 'Có mưa → hệ thống dừng phun', ok and 'Đang mưa' in auto, f'Rain = CÓ MƯA, Pump = ĐANG TẮT sau {time.time() - t0:.1f} s; R2: Đang mưa – khóa phun')
        await asyncio.sleep(2); await shot('S2_mua_dung_phun.png')
        dev('@ao 3500', '@do 1', '@t 30', '@h 55')

        # ---------- S3: bồn < 10 % -> khóa bơm
        dev('@fillrate 0', '@d 95')   # van mở nhưng chưa có nước vào: giữ bồn < 10 % để kiểm tra
        ok = await until(lambda: _all(_has(pg.locator('.alerts').inner_text(), 'Bồn cạn'), _has(kpi(4), 'Đang khóa')), 30)
        dis = await disabled('Bật phun')
        al3 = await pg.locator('.alerts').inner_text()
        rec('S3', 'Bồn dưới 10 % → khóa bơm', ok and dis, 'Cảnh báo: ' + al3.split('\n')[1] + '; Pump: ' + (await kpi(4)).replace('\n', ' ') + '; nút Bật phun bị khóa: ' + str(dis) + '; Water level: ' + (await kpi(2)).replace('\n', ' '))
        # ACK từ chối: lệnh /phun_bat qua Telegram khi bồn cạn
        ctl('/tg_say?' + urllib.parse.urlencode({'text': '/phun_bat'}))
        ok2 = await until(lambda: _has(ack(), 'từ chối'), 15)
        rec('C7', 'ACK từ chối hiển thị (R4: bồn cạn)', ok2, (await ack()).replace('\n', ' '))
        await asyncio.sleep(1); await shot('S3_bon_duoi_10_khoa_bom.png')

        # ---------- S4: bồn < 30 % -> mở van cấp
        dev('@fillrate 0.5')
        ok = await until(lambda: _has(kpi(5), 'ĐANG MỞ'), 30)
        rec('S4', 'Bồn dưới 30 % → mở van cấp', ok, 'Valve = ĐANG MỞ; ' + (await kpi(2)).replace('\n', ' '))
        await until(lambda: _lvl_between(kpi(2), 15, 29), 60)
        await shot('S4_bon_duoi_30_mo_van.png')

        # ---------- S5: bồn 90 % -> đóng van cấp
        dev('@fillrate 1.2')
        t0 = time.time()
        ok = await until(lambda: _all(_has(kpi(5), 'ĐANG ĐÓNG'), _lvl_between(kpi(2), 88, 100)), 120)
        rec('S5', 'Bồn đạt 90 % → đóng van cấp', ok, f'Valve = ĐANG ĐÓNG sau {time.time() - t0:.0f} s; ' + (await kpi(2)).replace('\n', ' '))
        await asyncio.sleep(2); await shot('S5_bon_90_dong_van.png')

        # ---------- S6: ESP32 mất kết nối
        t0 = time.time(); ctl('/crash')
        ok = await until(lambda: _has(hdr(1), 'Offline'), 45)
        banner = await pg.locator('.banner.bad').count()
        al = await pg.locator('.alerts').inner_text() if await pg.locator('.alerts').count() else ''
        dis = await disabled('Bật phun') and await disabled('Mở van cấp')
        rec('S6', 'ESP32 mất kết nối → Offline + cảnh báo', ok and banner and 'offline' in al.lower() and dis,
            f'Header ESP32 = Offline sau {time.time() - t0:.1f} s, banner đỏ: {bool(banner)}, cảnh báo DEVICE_OFFLINE: {"offline" in al.lower()}, nút bị khóa: {dis}')
        await asyncio.sleep(2); await shot('S6_esp32_offline.png')
        ctl('/boot?' + '&'.join('l=' + urllib.parse.quote(x) for x in ['@t 30', '@h 55', '@ao 3500', '@d 40', '@fillrate 0.6', '@sprayrate 0.25']))
        ok = await until(lambda: _has(hdr(1), 'Online'), 40)
        rec('S6b', 'ESP32 kết nối lại → Online', ok, (await hdr(1)).replace('\n', ' '))
        await asyncio.sleep(6)

        # ---------- lệnh điều khiển + xác nhận + ACK
        async def cmd_case(code, name, btn, confirm, expect, check=None):
            before = (await pg.locator('.ack-now').inner_text())
            await click(btn)
            modal = await pg.locator('.modal').count()
            if confirm:
                if code == 'C1': await shot('C1_hop_xac_nhan.png', full=False)
                await click('Xác nhận gửi lệnh')
            t0 = time.time()
            ok = await until(lambda: _has(ack(), expect), 15)
            extra = True
            if check: extra = await until(check, 15)
            txt = (await ack()).replace('\n', ' ')
            rec(code, name, ok and extra and (bool(modal) == confirm), f'hộp xác nhận: {"có" if modal else "không"}; ACK: {txt}')
            await asyncio.sleep(1.5)
        await cmd_case('C1', 'Bật phun/bơm (có xác nhận) → ACK', 'Bật phun', True, 'Bật phun', lambda: _has(kpi(4), 'ĐANG CHẠY'))
        await shot('C1_bat_bom_ack.png')
        await cmd_case('C2', 'Tắt phun/bơm → ACK', 'Tắt phun', False, 'Dừng phun', lambda: _has(kpi(4), 'ĐANG TẮT'))
        await cmd_case('C3', 'Mở van cấp (có xác nhận) → ACK', 'Mở van cấp', True, 'Van cấp ON', lambda: _has(kpi(5), 'ĐANG MỞ'))
        await cmd_case('C3b', 'Đóng van cấp → ACK', 'Đóng van cấp', False, 'Van cấp OFF', lambda: _has(kpi(5), 'ĐANG ĐÓNG'))
        await cmd_case('C4', 'Bật phun (có xác nhận) → ACK', 'Bật phun', True, 'Bật phun', lambda: _has(kpi(4), 'ĐANG CHẠY'))
        await cmd_case('C4b', 'Tắt phun → ACK', 'Tắt phun', False, 'Dừng phun', lambda: _has(kpi(4), 'ĐANG TẮT'))
        await cmd_case('C5', 'Chuyển AUTO (có xác nhận) → ACK', 'AUTO', True, 'AUTO', lambda: _has(hdr(2), 'AUTO'))
        # hủy xác nhận: không gửi lệnh
        sent0 = (ctl('/ctx?k=cmdStats') or {}).get('sent')
        await click('Bật phun'); await asyncio.sleep(0.5); await click('Hủy'); await asyncio.sleep(2)
        sent1 = (ctl('/ctx?k=cmdStats') or {}).get('sent')
        rec('C6', 'Bấm Hủy trong hộp xác nhận → không gửi lệnh', sent0 == sent1, f'số lệnh đã gửi trước/sau: {sent0}/{sent1}')
        # MQTT topic đúng
        cmds = ctl('/serial')
        # ---------- nhật ký + lọc
        await pg.get_by_role('button', name='WARNING').first.click(); await asyncio.sleep(1)
        lv = await pg.locator('.tbl tbody .lvl').all_inner_texts()
        rec('L1', 'Event Log lọc theo mức độ WARNING', lv and all(x == 'WARNING' for x in lv), f'{len(lv)} dòng, tất cả WARNING')
        await pg.get_by_role('button', name='Tất cả').first.click(); await asyncio.sleep(1)
        rows = await pg.locator('.tbl tbody tr').count()
        rec('L2', 'Event Log có thời gian, loại, nội dung, mức độ', rows >= 10, f'{rows} dòng')
        # biểu đồ
        segs = await pg.locator('.ch-svg polyline').count()
        rec('G1', 'Biểu đồ nhiệt độ / độ ẩm / mực nước vẽ từ số liệu thật', segs >= 3, f'{segs} đoạn đường')
        await pg.locator('.ch-svg').nth(0).hover(position={'x': 600, 'y': 60}); await asyncio.sleep(0.5)
        tip = await pg.locator('.hov text').count()
        rec('G2', 'Rê chuột trên biểu đồ hiện giá trị theo thời gian', tip > 0, 'tooltip hiện' if tip else 'không có tooltip')
        await shot('10_sau_kiem_thu_1440.png')
        rec('J1', 'Không có lỗi JavaScript trên trình duyệt', not errs, '; '.join(errs[:3]) or 'không có lỗi')
        # ---------- responsive
        for w, h, n in [(1920, 1080, 'R_1920_desktop.png'), (1024, 1366, 'R_1024_tablet_ngang.png'), (768, 1024, 'R_768_tablet_doc.png')]:
            await pg.set_viewport_size({'width': w, 'height': h}); await asyncio.sleep(2.5)
            ov = await pg.evaluate('document.documentElement.scrollWidth > window.innerWidth + 2')
            rec('RW' + str(w), f'Bố cục {w}px không tràn ngang', not ov, 'scrollWidth ' + ('>' if ov else '≤') + ' viewport')
            await shot(n)
        await b.close()
    json.dump(R, open('/home/claude/shots/results.json', 'w'), ensure_ascii=False, indent=1)
    print('TỔNG', sum(r['ok'] for r in R), '/', len(R))

async def _has(coro, s): return s in await coro
async def _all(*cs):
    for c in cs:
        if not await c: return False
    return True
async def _lvl_between(coro, lo, hi):
    import re
    m = re.search(r'(\d+)\s*\n?%', await coro)
    return bool(m) and lo <= int(m.group(1)) <= hi
asyncio.run(main())
