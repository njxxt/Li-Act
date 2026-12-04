#include <Wire.h>
#include <math.h>

const byte INA226 = 0x44;
const float R_SHUNT = 0.1;

const int NTC_PIN = A0;
const float R_FIXED = 10000.0;
const float R_NOMINAL = 10000.0;
const float BETA = 3950.0;
const float T_NOMINAL = 298.15;

bool readRegister(byte reg, uint16_t &value) {
  Wire.beginTransmission(INA226);
  Wire.write(reg);

  if (Wire.endTransmission() != 0)
    return false;

  if (Wire.requestFrom(INA226, (byte)2) != 2)
    return false;

  uint16_t hi = Wire.read();
  uint16_t lo = Wire.read();

  value = (hi << 8) | lo;
  return true;
}

void setup() {
  digitalWrite(3, LOW);
  pinMode(3, OUTPUT);
  pinMode(NTC_PIN, INPUT);

  Wire.begin();
  Serial.begin(9600);

  delay(1000);
  Serial.println("Li-Act: full sensor test");
}

void loop() {
  uint16_t rawBus, rawShunt;

  // Напряжение и ток
  if (readRegister(0x02, rawBus) &&
      readRegister(0x01, rawShunt)) {

    float voltage = rawBus * 0.00125;
    float current =
      (int16_t)rawShunt * 0.0000025 / R_SHUNT;

    Serial.print("U = ");
    Serial.print(voltage, 4);
    Serial.print(" V | I = ");
    Serial.print(current, 5);
    Serial.print(" A | ");

  } else {
    Serial.print("INA226 ERROR | ");
  }

  // Термистор
  int adc = analogRead(NTC_PIN);

  Serial.print("ADC = ");
  Serial.print(adc);

  if (adc > 0 && adc < 1023) {

    float resistance =
      R_FIXED * (1023.0 / adc - 1.0);

    float temperature = 1.0 / (
      1.0 / T_NOMINAL +
      log(resistance / R_NOMINAL) / BETA
    ) - 273.15;

    Serial.print(" | R_NTC = ");
    Serial.print(resistance, 0);
    Serial.print(" Ohm | T = ");
    Serial.print(temperature, 2);
    Serial.println(" C");

  } else {
    Serial.println(" | NTC ERROR");
  }

  delay(1000);
}
