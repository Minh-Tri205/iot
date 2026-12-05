// Broker MQTT cục bộ cho kiểm thử E2E – thay broker.hivemq.com. Cần: npm i aedes@0.51
// (aedes 1.x bỏ sót bản tin retained gửi ngay sau SUBSCRIBE của cùng client, nên dùng 0.51)
const aedes = require('aedes')();
const port = Number(process.argv[2] || 1883);
require('net').createServer(aedes.handle).listen(port, '127.0.0.1', () => console.log('broker', port));
