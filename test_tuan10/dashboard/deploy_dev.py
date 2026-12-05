# Đẩy flow tuần 10 vào Node-RED thử nghiệm: giữ node broker + Cấu hình đang chạy (đã vá cổng, lịch), chỉ restart node đổi
import json, sys, urllib.request
nr = json.load(open('/home/claude/stack.json'))['nr']
cur = json.load(urllib.request.urlopen(f'http://127.0.0.1:{nr}/flows'))
cur_by = {n['id']: n for n in cur}
new = json.load(open(sys.argv[1], encoding='utf-8'))
out = []
for n in new:
    if n['type'] == 'mqtt-broker' or n.get('name') == 'Cấu hình':
        out.append(cur_by.get(n['id'], n))
    else:
        out.append(n)
req = urllib.request.Request(f'http://127.0.0.1:{nr}/flows', data=json.dumps(out).encode(), method='POST',
    headers={'Content-Type': 'application/json', 'Node-RED-Deployment-Type': 'nodes'})
print(urllib.request.urlopen(req).read().decode()[:200])
