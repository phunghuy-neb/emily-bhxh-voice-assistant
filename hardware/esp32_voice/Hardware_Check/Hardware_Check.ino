/* Temporary hardware diagnostic; no Wi-Fi, server, credentials or NVS writes.
 * Buttons to GND: left GPIO17, middle GPIO3, right GPIO18 (same as Emily).
 * Mic: SD7 WS16 SCK15 L/R=GND, 3V3. OLED: SDA9 SCL8 0x3C, 3V3.
 * MAX98357A: BCLK4 LRC5 DIN6. Battery divider 105k/27k on GPIO1.
 * Serial 115200: 1/2/3=beep count, s=one beep, m=mic, o=OLED test, a=GPIO1 battery reading.
 * Left/right/middle = 1/2/3 beeps with mic feedback. This is NOT the product firmware.
 */
#include <Arduino.h>
#include <Wire.h>
#include <U8g2lib.h>
#include <ESP_I2S.h>
#include <algorithm>
#include <math.h>
#include "button_input.h"

constexpr int BUTTON_PINS[3] = {17, 3, 18};
const char *const BUTTON_NAMES[3] = {"LEFT", "MIDDLE", "RIGHT"};
constexpr int BATTERY_PIN = 1;
constexpr float DIVIDER = 132.0f / 27.0f;  // (R1 105k + R2 27k) / R2
// Approximate resting voltage per Li-ion cell, matching Battery_Check.
struct BatteryPoint { float volts; int percent; };
constexpr BatteryPoint BATTERY_CURVE[] = {
  {3.30f, 0}, {3.50f, 5}, {3.65f, 15}, {3.72f, 30},
  {3.80f, 50}, {3.90f, 70}, {4.05f, 90}, {4.20f, 100}
};
constexpr uint32_t MIC_RATE = 16000, SPEAKER_RATE = 16000;
constexpr size_t BLOCK = 256;
constexpr int TONE_PEAK = 1200;  // Same conservative ceiling as current firmware.
I2SClass mic(I2S_NUM_1), speaker(I2S_NUM_0);
constexpr uint8_t BUTTON_BEEPS[] = {1, 3, 2};  // left, middle, right
// 12 complete cycles in each 256-sample block at 16 kHz.
constexpr int TONE_HZ = 750;
constexpr int TONE_BLOCKS = 12, GAP_BLOCKS = 10, TAIL_BLOCKS = 24;
float sineTable[BLOCK], cosTable[BLOCK];
uint8_t pending[12];
unsigned head = 0, tail = 0;
int requested = 0, frame = 0, heard = 0, hits = 0, misses = 0;
bool inTone = false;
char result[30] = "PRESS A BUTTON";
// SH1106 has a two-column RAM offset. SSD1306 shifts text and leaves edge noise.
U8G2_SH1106_128X64_NONAME_F_HW_I2C oled(U8G2_R0, U8X8_PIN_NONE);
ButtonInput buttons[3];
bool oledReady = false, micReady = false, speakerReady = false;
uint32_t shortCount[3] = {}, longCount = 0, lastScreen = 0;
int lastButton = -1;
float micRms = 0;
int micPeak = 0;
unsigned micClipped = 0;
float batteryPinVolts = 0, batteryVolts = 0;
int batteryPercent = -1;
constexpr size_t BATTERY_SAMPLES = 32, BATTERY_TRIM = 4;
uint16_t batterySamples[BATTERY_SAMPLES];
size_t batterySampleCount = 0;
uint32_t lastBatterySample = 0;
uint16_t batteryMinMv = 0, batteryMaxMv = 0;
bool batterySampleReady = false;

int estimateBatteryPercent(float packVolts) {
  const float cell = packVolts / 3.0f;
  for (size_t i = 1; i < sizeof(BATTERY_CURVE) / sizeof(BATTERY_CURVE[0]); ++i) {
    if (cell <= BATTERY_CURVE[i].volts) {
      const BatteryPoint &lo = BATTERY_CURVE[i - 1], &hi = BATTERY_CURVE[i];
      const float part = (cell - lo.volts) / (hi.volts - lo.volts);
      return max(0, int(lroundf(lo.percent + part * (hi.percent - lo.percent))));
    }
  }
  return 100;
}

void updateBattery() {
  // Spread measurements over about one second without blocking audio.
  const uint32_t now = millis();
  if (uint32_t(now - lastBatterySample) < 30) return;
  lastBatterySample = now;
  batterySamples[batterySampleCount++] = analogReadMilliVolts(BATTERY_PIN);
  if (batterySampleCount < BATTERY_SAMPLES) return;
  batterySampleCount = 0;
  batterySampleReady = true;

  // Reject isolated spikes before smoothing between measurement windows.
  std::sort(batterySamples, batterySamples + BATTERY_SAMPLES);
  batteryMinMv = batterySamples[0];
  batteryMaxMv = batterySamples[BATTERY_SAMPLES - 1];
  uint32_t sum = 0;
  for (size_t i = BATTERY_TRIM; i < BATTERY_SAMPLES - BATTERY_TRIM; ++i) {
    sum += batterySamples[i];
  }
  batteryPinVolts = sum / float(BATTERY_SAMPLES - 2 * BATTERY_TRIM) / 1000.0f;
  const float measuredVolts = batteryPinVolts * DIVIDER;
  if (measuredVolts < 8.4f || measuredVolts > 12.7f) {
    batteryVolts = measuredVolts;
    batteryPercent = -1;
    return;
  }
  if (batteryPercent < 0) batteryVolts = measuredVolts;
  else batteryVolts += 0.15f * (measuredVolts - batteryVolts);

  const int percent = estimateBatteryPercent(batteryVolts);
  // A two-point deadband prevents flickering at integer percentage boundaries.
  if (batteryPercent < 0 || abs(percent - batteryPercent) >= 2 || percent == 0 || percent == 100) {
    batteryPercent = percent;
  }
}

void drawStatus() {
  if (!oledReady) return;
  oled.clearBuffer(); oled.setFont(u8g2_font_6x12_tf);
  oled.setCursor(2,10); oled.print("PIN ");
  if (!batterySampleReady) oled.print("DANG DO...");
  else if (batteryPercent >= 0) {
    oled.print(batteryPercent); oled.print("%  ");
    oled.print(batteryVolts,2); oled.print("V");
  } else oled.print("--% KIEM TRA DAY");
  oled.setCursor(2,23); oled.print(result);
  oled.setCursor(2,36); oled.print("RMS "); oled.print(micRms,0);
  oled.setCursor(2,49); oled.print("T:"); oled.print(min(shortCount[0],uint32_t(999)));
  oled.print(" G:"); oled.print(min(shortCount[1],uint32_t(999)));
  oled.print(" P:"); oled.print(min(shortCount[2],uint32_t(999)));
  oled.setCursor(2,62);
  if (lastButton >= 0) { oled.print("LAST: "); oled.print(BUTTON_NAMES[lastButton]); }
  else oled.print("L=1 R=2 M=3");
  oled.sendBuffer();
}
void queueBeeps(int count) {
  unsigned next = (tail + 1) % sizeof(pending);
  if (next == head) { Serial.println("BEEP QUEUE FULL"); return; }
  pending[tail] = count; tail = next;
}

void startSequence() {
  if (requested || head == tail) return;
  requested = pending[head]; head = (head + 1) % sizeof(pending);
  frame = heard = hits = misses = 0; inTone = false;
  snprintf(result, sizeof(result), "PLAY %d", requested);
  Serial.printf("PLAY %d at %d Hz peak=%d\n", requested, TONE_HZ, TONE_PEAK);
}

void audioBlock() {
  startSequence();
  int16_t stereo[BLOCK * 2] = {};
  const int period = TONE_BLOCKS + GAP_BLOCKS;
  const int phase = frame % period;
  if (requested && frame < requested * period && phase < TONE_BLOCKS) {
    for (size_t i = 0; i < BLOCK; ++i) {
      int sample = phase * BLOCK + i;
      float fade = min(1.0f, min(sample / 128.0f, (TONE_BLOCKS * BLOCK - 1 - sample) / 128.0f));
      int16_t value = lroundf(TONE_PEAK * fade * sineTable[i]);
      stereo[2*i] = stereo[2*i+1] = value;
    }
  }
  if (speakerReady && speaker.write(reinterpret_cast<uint8_t*>(stereo), sizeof(stereo)) != sizeof(stereo)) {
    speakerReady = false; Serial.println("SPEAKER WRITE ERROR");
  }
  int32_t raw[BLOCK];
  if (micReady && mic.readBytes(reinterpret_cast<char*>(raw), sizeof(raw)) != sizeof(raw)) {
    micReady = false; Serial.println("MIC READ ERROR");
  }
  if (micReady) {
    double sum = 0, square = 0, re = 0, im = 0;
    micPeak = 0; micClipped = 0;
    for (size_t i = 0; i < BLOCK; ++i) {
      int v = raw[i] >> 16;
      sum += v; square += double(v)*v; re += v*cosTable[i]; im += v*sineTable[i];
      micPeak = max(micPeak, abs(v));
      if (abs(v) >= 32767) ++micClipped;
    }
    micRms = sqrt(fmax(0.0, square/BLOCK - (sum/BLOCK)*(sum/BLOCK)));
    // Require a sustained narrow-band signal and a quiet gap before counting again.
    float tonePower = 2 * (re*re + im*im) / (BLOCK*BLOCK);
    bool present = tonePower > 16 && tonePower > 0.15f * micRms * micRms;
    if (requested) {
      hits = present ? hits + 1 : 0;
      misses = present ? 0 : misses + 1;
      if (!inTone && hits >= 3) { ++heard; inTone = true; }
      if (misses >= 3) inTone = false;
    }
  } else if (!speakerReady) {
    delay(16);
  }
  if (requested && ++frame >= requested * period + TAIL_BLOCKS) {
    snprintf(result, sizeof(result), "PLAY %d / MIC %d", requested, heard);
    Serial.printf("RESULT played=%d detected=%d tx=%d rx=%d\n", requested, heard, speakerReady, micReady);
    requested = 0;
    drawStatus();
  }
}
void oledTest() {
  if (!oledReady) { Serial.println("OLED NOT FOUND 0x3C"); return; }
  oled.clearBuffer(); oled.drawFrame(0,0,128,64);
  oled.drawCircle(40,23,6); oled.drawCircle(88,23,6);
  oled.drawLine(45,42,55,49); oled.drawLine(55,49,73,49); oled.drawLine(73,49,83,42);
  oled.sendBuffer(); lastScreen=millis();
}
void batteryReport() {
  updateBattery();
  Serial.printf("GPIO1=%.3f V (range %u..%u mV) -> RAW=%.2f V BATTERY~%.2f V; SOC=%d%% (voltage estimate)\n",
                batteryPinVolts, unsigned(batteryMinMv), unsigned(batteryMaxMv),
                batteryPinVolts * DIVIDER, batteryVolts, batteryPercent);
  drawStatus();
}
void setup() {
  Serial.begin(115200);  // Never wait for USB: also boots on standalone power.
  for (int pin : BUTTON_PINS) pinMode(pin,INPUT_PULLUP);
  analogSetPinAttenuation(BATTERY_PIN, ADC_11db);
  Wire.begin(9,8); Wire.setClock(400000); Wire.setTimeOut(100);
  Wire.beginTransmission(0x3C); oledReady=Wire.endTransmission()==0;
  if (oledReady) { oled.setI2CAddress(0x3C<<1); oled.setBusClock(400000); oled.begin(); }
  Serial.printf("Hardware check SH1106 + filtered battery; OLED=%s PSRAM=%u reset=%u\n",
                oledReady?"FOUND":"MISSING",unsigned(ESP.getPsramSize()),unsigned(esp_reset_reason()));
  Serial.println("BUTTON TEST: left=1 right=2 middle=3; MIC listens during beeps");
  for (size_t i = 0; i < BLOCK; ++i) {
    float angle = 2.0f * PI * TONE_HZ * i / MIC_RATE;
    sineTable[i] = sinf(angle); cosTable[i] = cosf(angle);
  }
  speaker.setPins(4,5,6);
  speakerReady = speaker.begin(I2S_MODE_STD, SPEAKER_RATE, I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_STEREO);
  mic.setPins(15,16,-1,7);
  micReady = mic.begin(I2S_MODE_STD, MIC_RATE, I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_MONO, I2S_STD_SLOT_LEFT);
  Serial.printf("I2S TX=%d RX=%d\n",speakerReady,micReady);
  for (int i = 0; i < 3; ++i)
    if (digitalRead(BUTTON_PINS[i]) == LOW) Serial.printf("WARNING %s reads LOW at boot: shorted to GND?\n", BUTTON_NAMES[i]);
  updateBattery();
  drawStatus();
}
void loop() {
  for (int i = 0; i < 3; ++i) {
    auto event=buttons[i].update(digitalRead(BUTTON_PINS[i])==LOW,millis());
    if (event==ButtonInput::Event::ShortPress) {
      ++shortCount[i]; lastButton=i;
      Serial.printf("%s SHORT %u\n",BUTTON_NAMES[i],unsigned(shortCount[i])); queueBeeps(BUTTON_BEEPS[i]); drawStatus();
    } else if (event==ButtonInput::Event::LongPress) {
      ++longCount; lastButton=i;
      Serial.printf("%s LONG %u\n",BUTTON_NAMES[i],unsigned(longCount)); queueBeeps(BUTTON_BEEPS[i]);
    }
  }
  if (Serial.available()) {
    char cmd=Serial.read();
    if (cmd>='1' && cmd<='3') queueBeeps(cmd - '0');
    else if (cmd=='s') queueBeeps(1);
    else if (cmd=='m') Serial.printf("MIC active=%d RMS=%.0f\n", micReady, micRms);
    else if (cmd=='o') oledTest();
    else if (cmd=='a') batteryReport();
  }
  audioBlock();
  updateBattery();
  if (uint32_t(millis()-lastScreen)>=1000) {
    lastScreen=millis();
    Serial.printf("RMS=%.0f PEAK=%d CLIPPED=%u HEAP=%u\n",
                  micRms,micPeak,micClipped,unsigned(ESP.getFreeHeap()));
    drawStatus();
  }
}
