from __future__ import annotations

import threading
from typing import Optional

from PyQt6.QtCore import QObject, pyqtSignal

from .config import AppConfig
from .controllers.arduino import ArduinoController
from .controllers.grbl import GrblController
from .gcode.parser import JobLine, parse_program


class JobRunner(QObject):
    """Streams a g-code program to GRBL, coordinating per-dot punches.

    Per-dot sync sequence (per CLAUDE.md):
        1. Send the move line to GRBL, wait for `ok`.
        2. Force planner flush with `G4 P0`, wait for `ok`.
        3. Poll `?` until state == Idle and feed == 0.
        4. Send PUNCH to Arduino, wait for DONE.
        5. Continue.
    Abort = feed-hold + soft-reset GRBL, then RETRACT the needle.
    """

    progress       = pyqtSignal(int, int)   # current_line_index, total_lines
    state_changed  = pyqtSignal(str)        # idle | running | paused | aborting | error
    job_finished   = pyqtSignal(bool, str)  # success, message
    log_message    = pyqtSignal(str)

    _STATES = ("idle", "running", "paused", "aborting", "error")

    def __init__(self,
                 grbl: GrblController,
                 arduino: ArduinoController,
                 cfg: AppConfig,
                 parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._grbl = grbl
        self._arduino = arduino
        self._cfg = cfg

        self._program: list[JobLine] = []
        self._worker: Optional[threading.Thread] = None
        self._pause_event = threading.Event()
        self._pause_event.set()                  # set = not paused
        self._abort_event = threading.Event()
        self._state = "idle"
        self._state_lock = threading.Lock()

    # ---- public API -------------------------------------------------------

    @property
    def state(self) -> str:
        with self._state_lock:
            return self._state

    def load_program(self, lines: list[str] | str) -> None:
        if isinstance(lines, str):
            lines = lines.splitlines()
        self._program = parse_program(lines, punch_marker=self._cfg.gcode.punch_marker)
        self.log_message.emit(f"Loaded {len(self._program)} lines.")

    def start(self) -> None:
        if self.state == "running" or self.state == "paused":
            self.log_message.emit("Job already in progress.")
            return
        if not self._program:
            self.log_message.emit("No program loaded.")
            self.job_finished.emit(False, "no program loaded")
            return
        if not self._grbl.connected:
            self.log_message.emit("GRBL not connected.")
            self.job_finished.emit(False, "grbl not connected")
            return
        if not self._arduino.connected:
            self.log_message.emit("Arduino not connected.")
            self.job_finished.emit(False, "arduino not connected")
            return

        self._abort_event.clear()
        self._pause_event.set()
        self._worker = threading.Thread(target=self._run, name="job-runner", daemon=True)
        self._set_state("running")
        self._worker.start()

    def pause(self) -> None:
        if self.state != "running":
            return
        self._pause_event.clear()
        self._grbl.feed_hold()
        self._set_state("paused")

    def resume(self) -> None:
        if self.state != "paused":
            return
        self._grbl.cycle_start()
        self._pause_event.set()
        self._set_state("running")

    def abort(self) -> None:
        if self.state in ("idle", "aborting"):
            return
        self._set_state("aborting")
        self._abort_event.set()
        self._pause_event.set()                 # unblock the worker if paused
        self._grbl.feed_hold()
        self._grbl.soft_reset()
        try:
            if self._arduino.connected:
                self._arduino.stop()
        except Exception as e:
            self.log_message.emit(f"Arduino stop failed during abort: {e}")

    # ---- worker -----------------------------------------------------------

    def _run(self) -> None:
        total = len(self._program)
        try:
            for idx, job_line in enumerate(self._program):
                if self._abort_event.is_set():
                    self._finish(False, "aborted")
                    return

                # honour pause
                self._pause_event.wait()
                if self._abort_event.is_set():
                    self._finish(False, "aborted")
                    return

                self.progress.emit(idx + 1, total)

                if job_line.gcode:
                    ok, resp = self._grbl.send_line(
                        job_line.gcode,
                        timeout=self._cfg.grbl.ok_timeout_s,
                    )
                    if not ok:
                        self._finish(False, f"GRBL rejected '{job_line.gcode}': {resp}")
                        return

                if job_line.punch:
                    if not self._grbl.wait_for_idle(
                        timeout=self._cfg.grbl.idle_timeout_s,
                        stop_event=self._abort_event,
                    ):
                        self._finish(False, "GRBL did not reach Idle in time")
                        return
                    if self._abort_event.is_set():
                        self._finish(False, "aborted")
                        return
                    if not self._arduino.punch(timeout=self._cfg.arduino.punch_timeout_s):
                        self._finish(False, "Arduino punch timed out")
                        return

            self._finish(True, "job complete")
        except Exception as e:
            self._finish(False, f"unhandled error: {e}")

    def _finish(self, success: bool, message: str) -> None:
        self._set_state("idle" if success else ("idle" if self._abort_event.is_set() else "error"))
        self.log_message.emit(message)
        self.job_finished.emit(success, message)

    def _set_state(self, s: str) -> None:
        with self._state_lock:
            self._state = s
        self.state_changed.emit(s)
