#include <Wire.h>

const byte INA226 = 0x44;
const float R_SHUNT = 0.1;

bool readRegister(byte reg, uint16_t &value) {
  Wire.beginTransmission(INA226);
  Wire.write(reg);

  if (Wire.endTransmission() != 0)
    return false;

  if (Wire.requestFrom(INA226, (byte)2) != 2)
    return false;

  uint16_t highByte = Wire.read();
  uint16_t lowByte = Wire.read();

  value = (highByte << 8) | lowByte;
  return true;
}

void setup() {
  digitalWrite(3, LOW);
  pinMode(3, OUTPUT);

  Serial.begin(9600);
  Wire.begin();

  delay(1000);

  Serial.println("Li-Act: measurement test");

  uint16_t id;

  if (readRegister(0xFF, id)) {
    Serial.print("Chip ID: 0x");
    Serial.println(id, HEX);
  }
}

void loop() {
  uint16_t rawBus;
  uint16_t rawShunt;

  if (!readRegister(0x02, rawBus) ||
      !readRegister(0x01, rawShunt)) {
    Serial.println("INA226 read error");
    delay(1000);
    return;
  }

  float voltage = rawBus * 0.00125;
  float shuntVoltage = (int16_t)rawShunt * 0.0000025;
  float current = shuntVoltage / R_SHUNT;
  float power = voltage * current;

  Serial.print("U = ");
  Serial.print(voltage, 4);

  Serial.print(" V | I = ");
  Serial.print(current, 5);

  Serial.print(" A | P = ");
  Serial.print(power, 5);
  Serial.println(" W");

  if (rawShunt == 0x7FFF || rawShunt == 0x8000) {
    Serial.println("WARNING: shunt range limit");
  }

  delay(1000);
}
