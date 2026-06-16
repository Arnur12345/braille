// Braille embosser punch driver — STEPPER version, non-blocking state machine.
// 28BYJ-48 stepper + ULN2003 driver board (IN1..IN4 -> pins 2,3,4,5).
// One step is taken per tick on a millis() schedule, so the loop never blocks
// and STOP can interrupt a punch in progress.
//
// Mechanism: from the HOME (retracted) position, "punch" rotates the shaft
// PUNCH_STEPS forward to drive the needle down, dwells, then rotates back to
// HOME to retract. Tune PUNCH_STEPS for travel/depth and step_interval for speed.
//
// Protocol (line-based, 9600 baud, newline terminated):
//   PUNCH                -> DONE       (steps down, dwells, steps back up)
//   STOP                 -> STOPPED    (if a punch was in progress)
//                           DONE       (if already idle)  — also re-homes
//   RETRACT              -> DONE       (return to HOME from idle)
//   PING                 -> PONG
//   STATUS               -> STATUS IDLE | STATUS BUSY
//   SET_STEPS <1..4096>  -> OK | ERR   (punch depth, in steps)
//   SET_DWELL <1..5000>  -> OK | ERR   (milliseconds held down)
//   SET_SPEED <1..50>    -> OK | ERR   (ms between steps; lower = faster)
//   anything else        -> ERR
//
// If PUNCH arrives while already punching: -> BUSY (no state change).
// On startup the sketch de-energizes the coils and emits READY.

static const uint8_t IN1 = 2;
static const uint8_t IN2 = 3;
static const uint8_t IN3 = 4;
static const uint8_t IN4 = 5;
static const uint8_t LED_PIN = 13;

uint16_t punch_steps    = 512;   // travel down (and back up). ~1/8 rev half-step
uint16_t punch_dwell_ms = 80;    // hold at the bottom
uint8_t  step_interval  = 2;     // ms between steps (2ms ≈ 500 half-steps/s)

// Half-step (8-phase) sequence for IN1..IN4 — high torque, smooth.
static const uint8_t HALF_STEP[8] = {
  0b1000, 0b1100, 0b0100, 0b0110,
  0b0010, 0b0011, 0b0001, 0b1001,
};

int8_t   phase      = 0;   // index into HALF_STEP
int32_t  position   = 0;   // steps away from HOME (0)
uint32_t last_step_ms = 0;

enum State { IDLE, PUNCHING_DOWN, DWELLING, PUNCHING_UP };
State    state            = IDLE;
uint32_t state_started_ms = 0;

void writeCoils(uint8_t mask) {
  digitalWrite(IN1, (mask & 0b1000) ? HIGH : LOW);
  digitalWrite(IN2, (mask & 0b0100) ? HIGH : LOW);
  digitalWrite(IN3, (mask & 0b0010) ? HIGH : LOW);
  digitalWrite(IN4, (mask & 0b0001) ? HIGH : LOW);
}

void releaseCoils() { writeCoils(0); }  // de-energize: no holding current/heat

// Advance one half-step in the given direction (+1 down, -1 up).
void stepOnce(int8_t dir) {
  phase = (phase + dir + 8) % 8;
  writeCoils(HALF_STEP[phase]);
  position += dir;
}

void start_punch() {
  state            = PUNCHING_DOWN;
  state_started_ms = millis();
  digitalWrite(LED_PIN, HIGH);
}

void hard_stop() {
  bool was_busy = (state != IDLE);
  state = PUNCHING_UP;            // drive back to HOME, then go idle
  digitalWrite(LED_PIN, LOW);
  // If we were already home, finish immediately.
  if (position == 0) { state = IDLE; releaseCoils(); }
  Serial.println(was_busy ? "STOPPED" : "DONE");
}

void tick() {
  if (state == IDLE) return;
  if (millis() - last_step_ms < step_interval) {
    // not time to step yet; but DWELL is timed separately below
    if (state != DWELLING) return;
  }

  switch (state) {
    case PUNCHING_DOWN:
      if (position < (int32_t)punch_steps) {
        stepOnce(+1);
        last_step_ms = millis();
      } else {
        state            = DWELLING;
        state_started_ms = millis();
      }
      break;

    case DWELLING:
      if (millis() - state_started_ms >= punch_dwell_ms) {
        state = PUNCHING_UP;
        digitalWrite(LED_PIN, LOW);
      }
      break;

    case PUNCHING_UP:
      if (position > 0) {
        stepOnce(-1);
        last_step_ms = millis();
      } else {
        state = IDLE;
        releaseCoils();
        Serial.println("DONE");
      }
      break;

    default: break;
  }
}

bool parse_uint(const String& s, uint16_t lo, uint16_t hi, uint16_t& out) {
  if (s.length() == 0) return false;
  for (uint16_t i = 0; i < s.length(); ++i) {
    if (!isDigit(s[i])) return false;
  }
  long v = s.toInt();
  if (v < lo || v > hi) return false;
  out = (uint16_t)v;
  return true;
}

String buf;

void handle(const String& cmd) {
  if (cmd == "PUNCH") {
    if (state != IDLE) { Serial.println("BUSY"); return; }
    start_punch();
    return;
  }
  if (cmd == "STOP" || cmd == "RETRACT") { hard_stop(); return; }
  if (cmd == "PING") { Serial.println("PONG"); return; }
  if (cmd == "STATUS") {
    Serial.print("STATUS ");
    Serial.println(state == IDLE ? "IDLE" : "BUSY");
    return;
  }

  int sp = cmd.indexOf(' ');
  if (sp > 0) {
    String key = cmd.substring(0, sp);
    String val = cmd.substring(sp + 1);
    val.trim();
    uint16_t v;
    if (key == "SET_STEPS" && parse_uint(val, 1, 4096, v)) { punch_steps    = v;            Serial.println("OK"); return; }
    if (key == "SET_DWELL" && parse_uint(val, 1, 5000, v)) { punch_dwell_ms = v;            Serial.println("OK"); return; }
    if (key == "SET_SPEED" && parse_uint(val, 1, 50,   v)) { step_interval  = (uint8_t)v;   Serial.println("OK"); return; }
  }

  Serial.println("ERR");
}

void setup() {
  Serial.begin(9600);
  pinMode(IN1, OUTPUT); pinMode(IN2, OUTPUT);
  pinMode(IN3, OUTPUT); pinMode(IN4, OUTPUT);
  pinMode(LED_PIN, OUTPUT);
  digitalWrite(LED_PIN, LOW);
  releaseCoils();
  Serial.println("READY");
}

void loop() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n' || c == '\r') {
      if (buf.length() > 0) { buf.trim(); handle(buf); buf = ""; }
    } else {
      buf += c;
      if (buf.length() > 64) buf = "";
    }
  }
  tick();
}
