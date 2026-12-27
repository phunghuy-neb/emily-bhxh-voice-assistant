#pragma once
#include <Arduino.h>
#include <U8g2lib.h>
#include <cmath>

enum class VoiceState { Idle, Listening, Thinking, Speaking };

// A moving envelope of the last two seconds of sound, sampled at display refresh.
class VoiceWaveform {
 public:
  void push(uint16_t level, bool playing) {
    const int signal = max(0, int(level) - (playing ? 16 : 65));
    heights_[next_] = min(16, int(sqrtf(float(signal)) * 0.65f));
    next_ = (next_ + 1) % kColumns;
  }

  void draw(U8G2& oled) const {
    constexpr int middle = 34;
    oled.drawHLine(3, middle, 122);
    for (size_t i = 0; i < kColumns; ++i) {
      int height = heights_[(next_ + i) % kColumns];
      if (height) oled.drawBox(3 + 3 * i, middle - height, 2, 2 * height + 1);
    }
  }

 private:
  static constexpr size_t kColumns = 41;
  uint8_t heights_[kColumns]{};
  size_t next_ = 0;
};
