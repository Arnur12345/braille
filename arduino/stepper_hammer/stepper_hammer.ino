// ============================================================================
//  stepper_hammer.ino  —  dead-simple "punch nonstop" test for the STEPPER
// ----------------------------------------------------------------------------
//  28BYJ-48 stepper + ULN2003 driver. No serial, no logic: rotates the shaft
//  PUNCH_STEPS forward (needle down), pauses, then back (needle up), forever.
//  Upload and watch it hammer.
//
//  Wiring:
//    ULN2003 IN1 -> pin 2
//    ULN2003 IN2 -> pin 3
//    ULN2003 IN3 -> pin 4
//    ULN2003 IN4 -> pin 5
//    ULN2003 5V/GND -> external 5V supply (NOT just USB) + shared GND with Uno
//    Stepper plugs into the white connector on the ULN2003 board.
//    LED (pin 13) lights while the needle is DOWN.
//
//  Tune the numbers below for depth / speed.
// ============================================================================

static const uint8_t IN1 = 2;
static const uint8_t IN2 = 3;
static const uint8_t IN3 = 4;
static const uint8_t IN4 = 5;
static const uint8_t LED_PIN = 13;

const uint16_t PUNCH_STEPS  = 512;  // travel down/up (half-steps). 4096 = 1 rev
const uint8_t  STEP_DELAY_MS = 2;   // ms between steps (lower = faster)
const uint16_t DOWN_PAUSE_MS = 150; // hold at bottom
const uint16_t UP_PAUSE_MS   = 150; // hold at top

static const uint8_t HALF_STEP[8] = {
  0b1000, 0b1100, 0b0100, 0b0110,
  0b0010, 0b0011, 0b0001, 0b1001,
};

int8_t phase = 0;

void writeCoils(uint8_t mask) {
  digitalWrite(IN1, (mask & 0b1000) ? HIGH : LOW);
  digitalWrite(IN2, (mask & 0b0100) ? HIGH : LOW);
  digitalWrite(IN3, (mask & 0b0010) ? HIGH : LOW);
  digitalWrite(IN4, (mask & 0b0001) ? HIGH : LOW);
}

void move(int8_t dir, uint16_t steps) {
  for (uint16_t i = 0; i < steps; ++i) {
    phase = (phase + dir + 8) % 8;
    writeCoils(HALF_STEP[phase]);
    delay(STEP_DELAY_MS);
  }
}

void setup() {
  pinMode(IN1, OUTPUT); pinMode(IN2, OUTPUT);
  pinMode(IN3, OUTPUT); pinMode(IN4, OUTPUT);
  pinMode(LED_PIN, OUTPUT);
}

void loop() {
  digitalWrite(LED_PIN, HIGH);
  move(+1, PUNCH_STEPS);   // needle down
  delay(DOWN_PAUSE_MS);

  digitalWrite(LED_PIN, LOW);
  move(-1, PUNCH_STEPS);   // needle up
  delay(UP_PAUSE_MS);
}
