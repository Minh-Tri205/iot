// Lớp giả lập Arduino tối thiểu để chạy firmware trên PC (chỉ dùng cho kiểm thử)
#pragma once
#include <cstdint>
#include <cmath>
#include <cstring>
#include <cstdio>
#include <cstdlib>
#include <cstdarg>
#include <string>
#include <functional>
using std::isnan;
typedef uint8_t byte;
typedef bool boolean;
#define HIGH 1
#define LOW 0
#define INPUT 0
#define OUTPUT 1
#define HEX 16
#define DEC 10
#ifndef constrain
#define constrain(amt,low,high) ((amt)<(low)?(low):((amt)>(high)?(high):(amt)))
#endif
#include "WString.h"

unsigned long millis();
unsigned long micros();
void delay(unsigned long ms);
void delayMicroseconds(unsigned int us);
void pinMode(uint8_t pin, uint8_t mode);
void digitalWrite(uint8_t pin, uint8_t val);
int  digitalRead(uint8_t pin);
int  analogRead(uint8_t pin);
unsigned long pulseIn(uint8_t pin, uint8_t state, unsigned long timeout);
long random(long howbig);
long random(long howsmall, long howbig);
void randomSeed(unsigned long seed);

class SimSerial {
public:
  void begin(unsigned long) {}
  size_t print(const char* s);
  size_t print(const String& s) { return print(s.c_str()); }
  size_t print(char c) { char b[2] = {c, 0}; return print(b); }
  size_t print(int v) { return printf("%d", v); }
  size_t print(unsigned long v) { return printf("%lu", v); }
  size_t print(long v) { return printf("%ld", v); }
  size_t print(double v, int d = 2) { char f[8]; snprintf(f, 8, "%%.%df", d); return printf(f, v); }
  size_t println() { return print("\n"); }
  template <typename T> size_t println(const T& v) { size_t n = print(v); print("\n"); return n; }
  size_t printf(const char* fmt, ...) __attribute__((format(printf, 2, 3)));
  int available();
  int read();
  void flush() {}
};
extern SimSerial Serial;
