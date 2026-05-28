// Braille embosser punch driver — non-blocking state machine.
// The loop never delays, so STOP can interrupt a punch in progress.
//
// Protocol (line-based, 9600 baud, newline terminated):
//   PUNCH              -> DONE       (servo punches, then retracts)
//   STOP               -> STOPPED    (if a punch was in progress)
//                         DONE       (if servo was already idle)
//   RETRACT            -> DONE       (alias for STOP from idle)
//   PING               -> PONG
//   STATUS             -> STATUS IDLE | STATUS BUSY
//   SET_PUNCH <0..180> -> OK | ERR
//   SET_RETRACT <0..180> -> OK | ERR
//   SET_DWELL <1..5000>  -> OK | ERR     (milliseconds)
//   anything else      -> ERR
//
// If PUNCH arrives while already punching: -> BUSY (no state change).
// On startup the sketch emits READY.

#include <Servo.h>

static const uint8_t  SERVO_PIN  = 9;
static const uint8_t  LED_PIN    = 13;
static const uint16_t SETTLE_MS  = 40;
static const uint32_t WATCHDOG_MS = 0;  // 0 = disabled; set e.g. 30000 for 30s safety retract

uint16_t punch_angle    = 90;
uint16_t retract_angle  = 0;
uint16_t punch_dwell_ms = 80;

Servo punchServo;
String buf;

enum State { IDLE, PUNCHING_DOWN, PUNCHING_UP };
State    state            = IDLE;
uint32_t state_started_ms = 0;
uint32_t last_command_ms  = 0;

void start_punch() {
  punchServo.write(punch_angle);
  state            = PUNCHING_DOWN;
  state_started_ms = millis();
  digitalWrite(LED_PIN, HIGH);
}

void retract_now() {
  punchServo.write(retract_angle);
  digitalWrite(LED_PIN, LOW);
}

void hard_stop() {
  bool was_busy = (state != IDLE);
  retract_now();
  state = IDLE;
  Serial.println(was_busy ? "STOPPED" : "DONE");
}

void tick() {
  if (state == PUNCHING_DOWN && millis() - state_started_ms >= punch_dwell_ms) {
    retract_now();
    state            = PUNCHING_UP;
    state_started_ms = millis();
  } else if (state == PUNCHING_UP && millis() - state_started_ms >= SETTLE_MS) {
    state = IDLE;
    Serial.println("DONE");
  }

  if (WATCHDOG_MS > 0 && last_command_ms != 0 &&
      millis() - last_command_ms > WATCHDOG_MS && state == IDLE) {
    retract_now();
    last_command_ms = 0;
  }
}

bool parse_uint(const String& s, uint16_t lo, uint16_t hi, uint16_t& out) {
  for (uint16_t i = 0; i < s.length(); ++i) {
    if (!isDigit(s[i])) return false;
  }
  long v = s.toInt();
  if (v < lo || v > hi) return false;
  out = (uint16_t)v;
  return true;
}

void handle(const String& cmd) {
  last_command_ms = millis();

  if (cmd == "PUNCH") {
    if (state != IDLE) { Serial.println("BUSY"); return; }
    start_punch();
    return;
  }
  if (cmd == "STOP" || cmd == "RETRACT") {
    hard_stop();
    return;
  }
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
    if (key == "SET_PUNCH"   && parse_uint(val, 0,    180,  v)) { punch_angle    = v; Serial.println("OK"); return; }
    if (key == "SET_RETRACT" && parse_uint(val, 0,    180,  v)) { retract_angle  = v; Serial.println("OK"); return; }
    if (key == "SET_DWELL"   && parse_uint(val, 1,    5000, v)) { punch_dwell_ms = v; Serial.println("OK"); return; }
  }

  Serial.println("ERR");
}

void setup() {
  Serial.begin(9600);
  pinMode(LED_PIN, OUTPUT);
  digitalWrite(LED_PIN, LOW);
  punchServo.attach(SERVO_PIN);
  retract_now();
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
  tick();
}
