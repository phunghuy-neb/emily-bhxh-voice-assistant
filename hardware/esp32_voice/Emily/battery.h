#pragma once
#include <Arduino.h>
#include <algorithm>
#include <cmath>

// Same 3S divider, resting-voltage curve and filter verified in Hardware_Check.
class BatteryMonitor {
 public:
  void begin() { analogSetPinAttenuation(kPin, ADC_11db); }
  void tick(uint32_t now) {
    if (uint32_t(now - lastSample_) < 30) return;
    lastSample_ = now;
    samples_[count_++] = analogReadMilliVolts(kPin);
    if (count_ < kSamples) return;
    count_ = 0;
    std::sort(samples_, samples_ + kSamples);
    uint32_t sum = 0;
    for (size_t i = kTrim; i < kSamples - kTrim; ++i) sum += samples_[i];
    const float measured = sum * (132.0f / 27.0f) / ((kSamples - 2 * kTrim) * 1000);
    if (measured < 8.4f || measured > 12.7f) {
      volts = measured;
      percent = -1;
      return;
    }
    volts = percent < 0 ? measured : volts + 0.15f * (measured - volts);
    const int next = estimate(volts / 3.0f);
    if (percent < 0 || abs(next - percent) >= 2 || next == 0 || next == 100) percent = next;
  }

  int percent = -1;
  float volts = 0;

 private:
  static int estimate(float cell) {
    struct Point { float volts; int percent; };
    constexpr Point curve[] = {
      {3.30f, 0}, {3.50f, 5}, {3.65f, 15}, {3.72f, 30},
      {3.80f, 50}, {3.90f, 70}, {4.05f, 90}, {4.20f, 100}
    };
    for (size_t i = 1; i < sizeof(curve) / sizeof(curve[0]); ++i) {
      const Point& hi = curve[i];
      if (cell > hi.volts) continue;
      const Point& lo = curve[i - 1];
      const float part = (cell - lo.volts) / (hi.volts - lo.volts);
      return std::max(0, int(lroundf(lo.percent + part * (hi.percent - lo.percent))));
    }
    return 100;
  }
  static constexpr int kPin = 1;
  static constexpr size_t kSamples = 32, kTrim = 4;
  uint16_t samples_[kSamples]{};
  size_t count_ = 0;
  uint32_t lastSample_ = 0;
};
