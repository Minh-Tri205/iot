// Broker MQTT cục bộ (aedes 0.51) cho kiểm thử – thay broker.hivemq.com
const aedes = require('/home/claude/aedes051/node_modules/aedes')();
const port = Number(process.argv[2] || 1883);
require('net').createServer(aedes.handle).listen(port, '127.0.0.1', () => console.log('broker', port));
