// ============================================================================
//  servo_test.ino  —  STANDALONE servo / needle test for the Braille embosser
// ----------------------------------------------------------------------------
//  Purpose: verify the punch servo physically works (needle goes DOWN then UP)
//  WITHOUT the desktop app or GRBL board. Just upload and watch.
//
//  Wiring (same as the real braille_punch sketch):
//    Servo signal  -> pin 9
//    Servo V+      -> 5V   (use a separate 5V supply if the servo is strong;
//                           tie its GND to the Arduino GND)
//    Servo GND     -> GND
//    On-board LED  -> pin 13 (lights while the needle is DOWN / punching)
//
//  Behaviour:
//    1. On boot it sweeps RETRACT -> PUNCH -> RETRACT once, slowly, so you can
//       confirm direction and travel.
//    2. Then it AUTO-CYCLES: punch down, dwell, retract, pause, repeat.
//       The LED is ON while the needle is down.
//
//  Optional manual control via Serial Monitor (9600 baud, "Newline" ending):
//    p           -> single punch (down + up)
//    d           -> needle DOWN and hold
//    u           -> needle UP / retract and hold
//    a           -> toggle auto-cycling on/off
//    + / -       -> nudge PUNCH angle by 5 deg (find the right depth)
//    [ / ]       -> nudge RETRACT angle by 5 deg
//    ?           -> print current angles
//
//  Once you confirm the needle travels correctly here, note the PUNCH and
//  RETRACT angles and copy them into config.json (servo_punch_angle /
//  servo_retract_angle) and/or the SET_PUNCH / SET_RETRACT defaults.
// ============================================================================

#include <Servo.h>

static const uint8_t SERVO_PIN = 9;
static const uint8_t LED_PIN   = 13;

// --- Tunables (edit these to match your mechanism) -------------------------
int      punch_angle    = 90;    // needle DOWN position (degrees)
int      retract_angle  = 0;     // needle UP / resting position (degrees)
uint16_t punch_dwell_ms = 300;   // how long the needle stays down each cycle
uint16_t cycle_pause_ms = 1000;  // pause between auto cycles
// ---------------------------------------------------------------------------

Servo punchServo;
bool   auto_cycle = true;

void goDown() {
  punchServo.write(punch_angle);
  digitalWrite(LED_PIN, HIGH);
}

void goUp() {
  punchServo.write(retract_angle);
  digitalWrite(LED_PIN, LOW);
}

void singlePunch() {
  goDown();
  delay(punch_dwell_ms);
  goUp();
  delay(200);  // let it settle
}

// Smooth one-time sweep so you can clearly see travel and direction.
void bootSweep() {
  goUp();
  delay(500);
  for (int a = retract_angle; a != punch_angle; a += (punch_angle > retract_angle ? 1 : -1)) {
    punchServo.write(a);
    delay(15);
  }
  digitalWrite(LED_PIN, HIGH);
  delay(500);
  for (int a = punch_angle; a != retract_angle; a += (retract_angle > punch_angle ? 1 : -1)) {
    punchServo.write(a);
    delay(15);
  }
  digitalWrite(LED_PIN, LOW);
  delay(500);
}

void printAngles() {
  Serial.print("PUNCH=");
  Serial.print(punch_angle);
  Serial.print("  RETRACT=");
  Serial.print(retract_angle);
  Serial.print("  DWELL=");
  Serial.print(punch_dwell_ms);
  Serial.print("ms  AUTO=");
  Serial.println(auto_cycle ? "ON" : "OFF");
}

int clampAngle(int a) {
  if (a < 0)   return 0;
  if (a > 180) return 180;
  return a;
}

void handleKey(char c) {
  switch (c) {
    case 'p': Serial.println("> single punch"); singlePunch();              break;
    case 'd': Serial.println("> down");          goDown();                   break;
    case 'u': Serial.println("> up");            goUp();                     break;
    case 'a': auto_cycle = !auto_cycle; Serial.print("> auto "); Serial.println(auto_cycle ? "ON" : "OFF"); break;
    case '+': punch_angle   = clampAngle(punch_angle   + 5); printAngles();  break;
    case '-': punch_angle   = clampAngle(punch_angle   - 5); printAngles();  break;
    case ']': retract_angle = clampAngle(retract_angle + 5); printAngles();  break;
    case '[': retract_angle = clampAngle(retract_angle - 5); printAngles();  break;
    case '?': printAngles();                                                 break;
    default: /* ignore newlines / other chars */                            break;
  }
}

void setup() {
  Serial.begin(9600);
  pinMode(LED_PIN, OUTPUT);
  digitalWrite(LED_PIN, LOW);
  punchServo.attach(SERVO_PIN);

  Serial.println("servo_test ready");
  Serial.println("keys: p=punch d=down u=up a=auto +/- punch [ ] retract ?=show");
  printAngles();

  bootSweep();
}

void loop() {
  // Manual keyboard control (optional).
  while (Serial.available()) {
    handleKey((char)Serial.read());
  }

  // Automatic punch cycling.
  if (auto_cycle) {
    singlePunch();
    delay(cycle_pause_ms);
  }
}
