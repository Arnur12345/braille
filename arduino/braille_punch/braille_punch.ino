// Braille embosser punch driver.
// Protocol (line-based, 9600 baud, newline terminated):
//   PUNCH    -> servo to PUNCH_ANGLE, dwell, return to RETRACT_ANGLE, reply DONE
//   RETRACT  -> force servo to RETRACT_ANGLE, reply DONE
//   PING     -> reply PONG
// Anything else -> reply ERR

#include <Servo.h>

static const uint8_t  SERVO_PIN      = 9;
static const uint16_t PUNCH_ANGLE    = 90;
static const uint16_t RETRACT_ANGLE  = 0;
static const uint16_t PUNCH_DWELL_MS = 80;
static const uint16_t SETTLE_MS      = 40;

Servo punchServo;
String buf;

void retract() {
  punchServo.write(RETRACT_ANGLE);
  delay(SETTLE_MS);
}

void punch() {
  punchServo.write(PUNCH_ANGLE);
  delay(PUNCH_DWELL_MS);
  punchServo.write(RETRACT_ANGLE);
  delay(SETTLE_MS);
}

void handle(const String& cmd) {
  if (cmd == "PUNCH")        { punch();   Serial.println("DONE"); }
  else if (cmd == "RETRACT") { retract(); Serial.println("DONE"); }
  else if (cmd == "PING")    {            Serial.println("PONG"); }
  else                       {            Serial.println("ERR"); }
}

void setup() {
  Serial.begin(9600);
  punchServo.attach(SERVO_PIN);
  retract();
  Serial.println("READY");
}

void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (buf.length() > 0) {
        buf.trim();
        handle(buf);
        buf = "";
      }
    } else {
      buf += c;
      if (buf.length() > 64) buf = "";
    }
  }
}
