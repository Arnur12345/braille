from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from typing import Optional

import serial
from PyQt6.QtCore import QObject, pyqtSignal

from ..config import StepperConfig


@dataclass
class _Pending:
    cmd: str
    expect: str           # expected reply, e.g. "DONE" or "PONG"
    done: threading.Event = field(default_factory=threading.Event)
    response: str = ""
    ok: bool = False


class ArduinoController(QObject):
    """Line-based controller for the stepper-driven punch Arduino.

    Protocol (see arduino/braille_punch/braille_punch.ino for the firmware side):
        PUNCH                 -> DONE          (punch + retract)
        STOP                  -> STOPPED|DONE  (abort an in-flight punch)
        RETRACT               -> DONE
        PING                  -> PONG
        STATUS                -> STATUS IDLE|BUSY
        SET_STEPS <n>         -> OK            (punch depth, in steps)
        SET_SPEED <ms>        -> OK            (ms between steps)
        SET_DWELL <ms>        -> OK

    A STOP issued mid-punch causes the host's pending PUNCH future to resolve
    with ok=False, response='stopped'. STOP itself bypasses the write lock so
    it remains responsive even when another thread is waiting on PUNCH.
    """

    log_tx = pyqtSignal(str)
    log_rx = pyqtSignal(str)
    connection_changed = pyqtSignal(bool)
    error_received = pyqtSignal(str)

    def __init__(self, punch_timeout_s: float = 3.0,
                 handshake_timeout_s: float = 5.0,
                 parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._punch_timeout = punch_timeout_s
        self._handshake_timeout = handshake_timeout_s

        self._ser: Optional[serial.Serial] = None
        self._reader: Optional[threading.Thread] = None
        self._stop_flag = threading.Event()

        self._write_lock = threading.Lock()
        self._pending_lock = threading.Lock()
        self._pending: Optional[_Pending] = None
        self._raw_write_lock = threading.Lock()   # used by stop() to bypass _write_lock

    @property
    def connected(self) -> bool:
        return self._ser is not None and self._ser.is_open

    def connect(self, port: str, baud: int = 9600) -> None:
        if self.connected:
            raise RuntimeError("Arduino already connected")
        try:
            self._ser = serial.Serial(port, baudrate=baud, timeout=0.1, write_timeout=2.0)
        except serial.SerialException as e:
            raise RuntimeError(f"Could not open Arduino port {port}: {e}") from e

        self._stop_flag.clear()
        self._reader = threading.Thread(target=self._read_loop, name="arduino-reader", daemon=True)
        self._reader.start()
        # Arduino resets on DTR — wait for sketch to come up.
        time.sleep(1.8)
        self.connection_changed.emit(True)

    def disconnect(self) -> None:
        # Best-effort: retract the needle so it isn't left extended.
        if self.connected:
            try:
                self._raw_write(b"STOP\n")
            except Exception:
                pass
        self._stop_flag.set()
        if self._reader and self._reader.is_alive():
            self._reader.join(timeout=1.0)
        if self._ser:
            try:
                self._ser.close()
            except Exception:
                pass
        self._ser = None
        with self._pending_lock:
            if self._pending:
                self._pending.response = "disconnected"
                self._pending.ok = False
                self._pending.done.set()
                self._pending = None
        self.connection_changed.emit(False)

    # ---- commands ---------------------------------------------------------

    def punch(self, timeout: Optional[float] = None) -> bool:
        ok, _ = self._send("PUNCH", "DONE", timeout or self._punch_timeout)
        return ok

    def retract(self, timeout: Optional[float] = None) -> bool:
        ok, _ = self._send("RETRACT", "DONE", timeout or self._punch_timeout)
        return ok

    def ping(self, timeout: Optional[float] = None) -> bool:
        ok, _ = self._send("PING", "PONG", timeout or self._handshake_timeout)
        return ok

    def stop(self) -> None:
        """Immediately abort any in-flight punch. Fire-and-forget.

        If a punch() is blocked waiting for DONE, the firmware's STOPPED reply
        will resolve it with ok=False, response='stopped'. Safe to call from
        any thread (does not take _write_lock).
        """
        if not self.connected:
            return
        try:
            self._raw_write(b"STOP\n")
            self.log_tx.emit("STOP")
        except serial.SerialException:
            pass

    def set_steps(self, steps: int) -> bool:
        ok, _ = self._send(f"SET_STEPS {int(steps)}", "OK", self._handshake_timeout)
        return ok

    def set_speed_ms(self, ms: int) -> bool:
        ok, _ = self._send(f"SET_SPEED {int(ms)}", "OK", self._handshake_timeout)
        return ok

    def set_dwell_ms(self, ms: int) -> bool:
        ok, _ = self._send(f"SET_DWELL {int(ms)}", "OK", self._handshake_timeout)
        return ok

    def push_stepper_config(self, stepper: StepperConfig) -> bool:
        """Send steps + speed + dwell to the Arduino. True only if all 3 ack OK."""
        return (
            self.set_steps(stepper.punch_steps)
            and self.set_speed_ms(stepper.step_interval_ms)
            and self.set_dwell_ms(stepper.punch_dwell_ms)
        )

    # ---- internals --------------------------------------------------------

    def _raw_write(self, payload: bytes) -> None:
        if not self._ser:
            return
        with self._raw_write_lock:
            self._ser.write(payload)

    def _send(self, cmd: str, expect: str, timeout: float) -> tuple[bool, str]:
        if not self.connected:
            raise RuntimeError("Arduino not connected")
        pending = _Pending(cmd=cmd, expect=expect)
        with self._write_lock:
            with self._pending_lock:
                self._pending = pending
            try:
                self._raw_write((cmd + "\n").encode("ascii"))
            except serial.SerialException as e:
                with self._pending_lock:
                    self._pending = None
                raise RuntimeError(f"Arduino write failed: {e}") from e
            self.log_tx.emit(cmd)

        if not pending.done.wait(timeout):
            with self._pending_lock:
                if self._pending is pending:
                    self._pending = None
            return False, "timeout"
        return pending.ok, pending.response

    def _read_loop(self) -> None:
        assert self._ser is not None
        buf = bytearray()
        while not self._stop_flag.is_set():
            try:
                chunk = self._ser.read(128)
            except serial.SerialException:
                break
            if not chunk:
                continue
            buf.extend(chunk)
            while b"\n" in buf:
                raw, _, rest = buf.partition(b"\n")
                buf = bytearray(rest)
                line = raw.decode("ascii", errors="replace").strip("\r\n ")
                if line:
                    self._dispatch_line(line)

    def _dispatch_line(self, line: str) -> None:
        self.log_rx.emit(line)
        if line == "READY":
            return
        if line == "ERR":
            self.error_received.emit("ERR from Arduino")
            self._resolve_pending(ok=False, response="ERR")
            return
        if line == "BUSY":
            self._resolve_pending(ok=False, response="busy")
            return
        if line == "STOPPED":
            # Resolves any in-flight punch as not-ok; a separate STOP issuer
            # (which bypasses _write_lock) is fire-and-forget.
            self._resolve_pending(ok=False, response="stopped")
            return
        with self._pending_lock:
            pending = self._pending
        if pending and line == pending.expect:
            self._resolve_pending(ok=True, response=line)

    def _resolve_pending(self, ok: bool, response: str) -> None:
        with self._pending_lock:
            if self._pending:
                self._pending.ok = ok
                self._pending.response = response
                self._pending.done.set()
                self._pending = None
