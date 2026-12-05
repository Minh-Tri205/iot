#!/bin/bash
# build.sh <main.cpp> <output>   – biên dịch firmware + bộ giả lập thành chương trình chạy trên PC
set -e
D=$(cd "$(dirname "$0")" && pwd)
AJ=${ARDUINOJSON_DIR:-/tmp/ArduinoJson/src}
gcc -c -O1 -w -I$D/inc $D/inc/stdlib_noniso.c -o /tmp/stdlib_noniso.o
g++ -std=gnu++17 -O1 -g -w -I$D/inc -I$AJ \
  -DARDUINOJSON_ENABLE_ARDUINO_STRING=1 -DARDUINOJSON_ENABLE_ARDUINO_STREAM=0 \
  -DARDUINOJSON_ENABLE_ARDUINO_PRINT=0 -DARDUINOJSON_ENABLE_PROGMEM=0 -DARDUINO=10819 -DSIM_TANK=0 \
  -include $D/inc/Arduino.h -x c++ "$1" -x none $D/harness.cpp $D/inc/WString.cpp /tmp/stdlib_noniso.o -o "$2"
