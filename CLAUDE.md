

**Project: Braille Embosser Controller — dual-port GRBL + Arduino app**

I'm building a desktop application to control a Braille embosser. Build it from scratch (you may study or borrow patterns from open-source GRBL senders like Universal Gcode Sender, bCNC, gSender, or grbl-streamer, but write clean code I own).

**Hardware setup:**
- A GRBL controller board (standalone, not Arduino-based) handles X/Y motion. Connects via USB serial, GRBL 1.1, 115200 baud. Speaks standard G-code with the `ok`/`error:` handshake and `?` status reports.
- A separate Arduino (own USB serial port) drives a servo motor with a needle. When triggered, the servo rotates to punch a Braille dot, then returns.
- The two boards are NOT wired together. The app is the coordinator: it streams G-code to GRBL, and at each dot location it commands the Arduino to punch.

**Critical requirement — synchronization:** the servo must punch only when the GRBL stage has fully stopped at the target X/Y. So after a move, wait for GRBL `ok`, then ensure motion is actually complete (use `G4 P0` dwell-to-buffer-empty and/or poll `?` until state is `Idle` and velocity is zero) BEFORE sending the punch command to the Arduino. Then wait for the Arduino to confirm the punch is done before continuing.

**What to build:**

1. **Serial layer**
   - Open and manage two independent serial ports concurrently (one for GRBL, one for Arduino), each on its own thread/async task with proper buffering and reconnection handling.
   - GRBL streaming with correct flow control: send line, wait for `ok`/`error:`, handle `error:`/`alarm` states, support feed-hold `!`, resume `~`, soft-reset Ctrl-X. Parse `?` status reports (state, MPos/WPos).
   - Simple Arduino protocol: app sends a command like `PUNCH\n`, Arduino replies `DONE\n`. Define this protocol clearly and generate a matching minimal Arduino sketch (read serial, on `PUNCH` rotate servo to punch angle, dwell, return, reply `DONE`).

2. **Coordinator / job runner**
   - Takes a G-code program, streams it to GRBL, and at each marked dot point performs the synchronized punch sequence described above.
   - Decide on a convention for marking a dot: e.g. treat `M3 S...` (or a custom marker comment like `; PUNCH`) in the G-code as the punch trigger. Recommend the cleanest approach and implement it.
   - Job controls: start, pause, resume, stop/abort (abort must safely feed-hold GRBL and leave the servo retracted).

3. **GUI**
   - Connect/disconnect for each port with port dropdowns and baud selection.
   - Manual jog controls for GRBL (X/Y +/-, set zero/home), a manual "Test Punch" button for the Arduino.
   - Load a G-code file, show progress (line X of N), live GRBL state/position readout, and a log console showing raw serial TX/RX for both ports.
   - Big emergency-stop button.

4. **(Optional, stub it for now) Text → Braille → G-code generator:** a module that later converts input text into Grade-1 Braille dot patterns and emits G-code with punch markers. Just scaffold the interface now.

**Tech stack:** Python with `pyserial` for serial, and a GUI in PyQt (or Tkinter if simpler — recommend and justify your choice). Cross-platform but primary target Windows. Structure as a proper project with separate modules (serial/grbl, serial/arduino, coordinator, gui, gcode), a `requirements.txt`, and a README explaining setup, wiring assumptions, and the Arduino sketch upload steps.

**Constraints / notes:**
- Only one program can own a COM port at a time — make connection errors clear to the user (e.g. "port busy, close LaserGRBL").
- Don't block the GUI thread on serial I/O.
- Add config (JSON or similar) for baud rates, servo punch/retract angles, dwell times, and the punch-trigger convention.

Start by proposing the project structure and the GRBL/Arduino synchronization design, confirm the approach with me, then implement incrementally with the serial layer first.
