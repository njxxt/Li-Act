#include <Wire.h>

void setup() {
  digitalWrite(3, LOW);
  pinMode(3, OUTPUT);

  Serial.begin(9600);
  Wire.begin();
  Wire.setClock(100000);

  delay(1000);
}

void loop() {
  int devices = 0;
  Serial.println("Scanning I2C...");

  for (byte address = 1; address < 127; address++) {
    Wire.beginTransmission(address);

    if (Wire.endTransmission() == 0) {
      devices++;

      Serial.print("Device found: 0x");
      Serial.println(address, HEX);

      Wire.beginTransmission(address);
      Wire.write(0xFE);

      byte error = Wire.endTransmission();

      if (error == 0) {
        if (Wire.requestFrom(address, (byte)2) == 2) {
          uint16_t id = Wire.read();
          id = (id << 8) | Wire.read();

          Serial.print("Manufacturer ID: 0x");
          Serial.println(id, HEX);
        }
      } else {
        Serial.print("Register error: ");
        Serial.println(error);
      }
    }
  }

  if (devices == 0) {
    Serial.println("No I2C devices found");
  }

  Serial.println("----------------");
  delay(3000);
}
