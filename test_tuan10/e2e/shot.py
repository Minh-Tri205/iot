import sys, json, asyncio
from playwright.async_api import async_playwright
# shot.py <out.png> <width> [height] [wait_s] [fullpage 0|1]
out, w = sys.argv[1], int(sys.argv[2]); h = int(sys.argv[3]) if len(sys.argv) > 3 else 900
wait = float(sys.argv[4]) if len(sys.argv) > 4 else 4; full = (sys.argv[5] == "1") if len(sys.argv) > 5 else True
nr = json.load(open('/home/claude/stack.json'))['nr']
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        pg = await b.new_page(viewport={'width': w, 'height': h})
        errs = []
        pg.on('console', lambda m: errs.append(m.text) if m.type == 'error' else None)
        await pg.goto(f'http://127.0.0.1:{nr}/dashboard/phunsuong')
        await pg.wait_for_timeout(wait * 1000)
        await pg.screenshot(path=out, full_page=full)
        print('errors:', errs[:5])
        await b.close()
asyncio.run(main())
