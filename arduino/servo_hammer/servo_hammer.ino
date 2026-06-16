// ============================================================================
//  servo_hammer.ino  —  dead-simple "hit the servo nonstop" test
// ----------------------------------------------------------------------------
//  No serial commands, no logic. Just slams the needle DOWN and UP forever.
//  Upload and watch / listen to it hammer.
//
//  Wiring:
//    Servo signal -> pin 9
//    Servo V+     -> 5V   (separate 5V supply if the servo is strong; share GND)
//    Servo GND    -> GND
//    LED (pin 13) -> lights while needle is DOWN
//
//  Tune the four numbers below to change depth / speed.
// ============================================================================

#include <Servo.h>

static const uint8_t SERVO_PIN = 9;
static const uint8_t LED_PIN   = 13;

const int      PUNCH_ANGLE   = 90;   // needle DOWN
const int      RETRACT_ANGLE = 0;    // needle UP
const uint16_t DOWN_MS       = 150;  // time held down
const uint16_t UP_MS         = 150;  // time held up

Servo punchServo;

void setup() {
  pinMode(LED_PIN, OUTPUT);
  punchServo.attach(SERVO_PIN);
}

void loop() {
  punchServo.write(PUNCH_ANGLE);   // down
  digitalWrite(LED_PIN, HIGH);
  delay(DOWN_MS);

  punchServo.write(RETRACT_ANGLE); // up
  digitalWrite(LED_PIN, LOW);
  delay(UP_MS);
}
