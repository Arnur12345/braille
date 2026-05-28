# Braille Embosser Controller

Desktop app that coordinates a **GRBL 1.1 motion controller** and a **separate Arduino servo punch** to emboss Braille. The two boards are *not* wired to each other — the app is the synchronization point. It streams G-code to GRBL, waits for the XY stage to be fully stopped at each marked dot location, then commands the Arduino to punch.

Primary target: Windows. Cross-platform (macOS / Linux) supported.

---

## Hardware assumptions

| Board | Role | Connection |
|-------|------|------------|
| GRBL controller | X/Y motion | USB serial, 115200 baud, GRBL 1.1 firmware |
| Arduino (any AVR or compatible) | Servo punch | USB serial, 9600 baud, sketch in `arduino/braille_punch/` |

**The two boards are independent.** No wires between them. The PC owns both ports.

Servo wiring on the Arduino:
- Servo signal → digital pin 9 (edit `SERVO_PIN` in the sketch to change)
- Servo + → external 5 V supply (do **not** power a torque-y servo from USB)
- Servo − and Arduino GND tied together

---

## GRBL ↔ Arduino synchronization

For every line marked as a punch trigger, the app runs this exact sequence:

1. Send the G-code move (`G0 X.. Y..`) to GRBL, wait for `ok`.
2. Send `G4 P0` to force the planner queue to flush, wait for `ok`.
3. Poll `?` status reports until GRBL reports `Idle` **and** feed-rate is zero.
4. Send `PUNCH\n` to the Arduino.
5. Wait for `DONE\n` from the Arduino.
6. Continue to the next line.

Abort (E-stop) path: feed-hold `!` → soft-reset `Ctrl-X` on GRBL, then `RETRACT\n` on the Arduino so the needle is never left extended.

### Punch-trigger convention

A line equal to `; PUNCH` (case-insensitive, configurable via `config.json → gcode.punch_marker`) is treated as a punch command. Trailing `; PUNCH` on a move line also works:

```
G0 X3.0 Y0.0
; PUNCH
G0 X3.0 Y2.5 ; PUNCH
```

GRBL never sees the marker line — the coordinator filters it out.

---

## Setup

```bash
python3 -m venv .venv
source .venv/bin/activate         # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Run the app:

```bash
python -m braille_app.main
# or with a custom config:
python -m braille_app.main --config path/to/config.json
```

Run the tests:

```bash
pip install pytest
pytest -v
```

---

## Uploading the Arduino sketch

1. Open `arduino/braille_punch/braille_punch.ino` in the Arduino IDE.
2. Edit the constants at the top (`PUNCH_ANGLE`, `RETRACT_ANGLE`, `PUNCH_DWELL_MS`, `SERVO_PIN`) for your hardware.
3. Select your board and port.
4. Upload.
5. Open the Serial Monitor at **9600 baud**, send `PING` → it should reply `PONG`.

---

## Using the app

1. **Connect** — pick the GRBL port and the Arduino port from the dropdowns and click Connect on each row. If a port is missing, click Refresh.
   - "Port busy" usually means another program (LaserGRBL, Arduino Serial Monitor, etc.) is holding it. Close that program and retry.
2. **Jog** — use the X/Y buttons to position the stage. Choose step size and feed rate. Click *Set Zero* once the needle is over your work origin.
3. **Test Punch** — verifies the Arduino link without running any motion.
4. **Load G-code** — load a `.gcode` / `.nc` / `.ngc` file containing punch markers.
5. **Start / Pause / Resume / Stop** — controls the job.
6. **EMERGENCY STOP** (red button, top of window) — feed-holds + soft-resets GRBL and retracts the servo immediately.

---

## Project layout

```
braille_app/
  config.py              dataclass config + JSON loader
  main.py                Qt application entry point
  controllers/
    grbl.py              GRBL 1.1 streamer (ok/error handshake, ?/!/~/Ctrl-X)
    arduino.py           PUNCH/DONE protocol
  coordinator.py         JobRunner — streams gcode and synchronises punches
  gcode/
    parser.py            program parser + punch-marker detection
    braille.py           text -> braille dots -> g-code (scaffold)
  gui/                   PyQt6 widgets (main window, connection, jog, job, log, e-stop)
arduino/braille_punch/
  braille_punch.ino      servo sketch (PUNCH/RETRACT/PING protocol)
tests/                   pytest unit tests for the parsers and config
examples/hello.gcode     a minimal one-dot program
config.json              runtime config: ports, bauds, servo angles, dwell, marker
```

---

## Configuration (`config.json`)

```json
{
  "grbl":    { "baud": 115200, "status_poll_interval_s": 0.1, "idle_timeout_s": 10, "ok_timeout_s": 5 },
  "arduino": { "baud": 9600, "punch_timeout_s": 3, "handshake_timeout_s": 5 },
  "servo":   { "punch_angle_deg": 90, "retract_angle_deg": 0, "punch_dwell_ms": 80 },
  "gcode":   { "punch_marker": "; PUNCH", "strip_comments_to_grbl": true },
  "braille": { "dot_spacing_mm": 2.5, "char_spacing_mm": 6.0, "line_spacing_mm": 10.0, "feed_rate_mm_per_min": 1500 }
}
```

The `servo` block on the PC side is currently informational — the live values are baked into the Arduino sketch. A future revision can push them to the Arduino over serial at connect time.

---

## Status

| Component | Status |
|-----------|--------|
| GRBL streamer (ok/error, realtime, status poll) | implemented |
| Arduino PUNCH/DONE protocol                    | implemented |
| Coordinator with per-dot sync                  | implemented |
| PyQt6 GUI (connect, jog, job, log, E-stop)     | implemented |
| Text → Grade-1 Braille translator              | scaffold (a–j + space) — full translator pending |
| Unit tests (parsers, config)                   | 16 passing |
