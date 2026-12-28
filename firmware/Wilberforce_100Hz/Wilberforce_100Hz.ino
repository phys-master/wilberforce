// Classic Nano ATmega328P, Arduino AVR Boards 1.8.7. No TFT.
#include <Wire.h>

uint8_t imu = 0;
uint32_t lastProbe, lastSample;
constexpr uint32_t SAMPLE_MS = 10;

bool readRegs(uint8_t addr, uint8_t reg, uint8_t *dest, uint8_t count) {
  Wire.beginTransmission(addr);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(addr, count) != count) return false;
  for (uint8_t i=0; i<count; ++i) dest[i] = Wire.read();
  return true;
}

bool setReg(uint8_t addr, uint8_t reg, uint8_t val) {
  Wire.beginTransmission(addr);
  Wire.write(reg);
  Wire.write(val);
  return Wire.endTransmission() == 0;
}

void probe() {
  lastProbe = millis();
  imu = 0;
  for (uint8_t a=0x68; a<=0x69; ++a) {
    uint8_t id;
    if (readRegs(a, 0x75, &id, 1) && id == 0x68 &&
        setReg(a, 0x6B, 1) && setReg(a, 0x1B, 0) && setReg(a, 0x1A, 5)) {
      imu = a;
      return;
    }
  }
}

void setup() {
  Serial.begin(115200);
  Serial.println(F("ms,adc,ir_cm_approx,gyro_z_dps"));
  Wire.begin();
  Wire.setWireTimeout(2500, true);
  probe();
  lastSample = millis();
}

void loop() {
  if (!imu && millis()-lastProbe >= 2000UL) probe();
  const uint32_t now = millis();
  if (now-lastSample < SAMPLE_MS) return;
  lastSample += SAMPLE_MS;
  if (now-lastSample >= SAMPLE_MS) lastSample = now;

  const int adc = analogRead(A0);
  // Rough inverse model at nominal 5 V: cm ~ 27 / (V - 0.1).
  // Replace constants with measurements on the actual reflector.
  const float volt = adc * (5.0f/1023.0f);
  const float cm = volt > 0.1f ? 27.0f/(volt-0.1f) : NAN;
  float z = NAN;
  if (imu && now-lastProbe >= 100UL) {
    uint8_t b[2];
    if (readRegs(imu, 0x47, b, 2)) {
      int16_t raw = (int16_t)(((uint16_t)b[0]<<8) | b[1]);
      z = raw / 131.0f; // FS_SEL 0, +/-250 deg/s
    } else {
      imu = 0;
      lastProbe = now;
    }
  }
  Serial.print(now); Serial.print(',');
  Serial.print(adc); Serial.print(',');
  if (cm >= 10 && cm <= 80) Serial.print(cm, 2);
  else Serial.print(F("nan"));
  Serial.print(',');
  if (isnan(z)) Serial.println(F("nan"));
  else Serial.println(z, 2);
}
