from __future__ import annotations

import re
import threading
import time
from dataclasses import dataclass, field
from typing import Optional

import serial
from PyQt6.QtCore import QObject, pyqtSignal


# GRBL 1.1 status report:  <Idle|MPos:0.000,0.000,0.000|FS:0,0|WCO:0.000,0.000,0.000>
_STATUS_RE = re.compile(r"<([^>]+)>")
_MPOS_RE   = re.compile(r"MPos:(-?\d+\.\d+),(-?\d+\.\d+),(-?\d+\.\d+)")
_WPOS_RE   = re.compile(r"WPos:(-?\d+\.\d+),(-?\d+\.\d+),(-?\d+\.\d+)")
_FS_RE     = re.compile(r"FS:(\d+(?:\.\d+)?),(\d+(?:\.\d+)?)")


@dataclass
class GrblStatus:
    state: str = "Unknown"           # Idle, Run, Hold, Jog, Alarm, Door, Check, Home, Sleep
    mpos: tuple[float, float, float] = (0.0, 0.0, 0.0)
    wpos: Optional[tuple[float, float, float]] = None
    feed: float = 0.0
    spindle: float = 0.0
    raw: str = ""

    @property
    def is_idle(self) -> bool:
        return self.state == "Idle"

    @property
    def is_stopped(self) -> bool:
        return self.is_idle and self.feed == 0.0


def parse_status(line: str) -> Optional[GrblStatus]:
    m = _STATUS_RE.search(line)
    if not m:
        return None
    body = m.group(1)
    fields = body.split("|")
    if not fields:
        return None
    st = GrblStatus(state=fields[0], raw=line)
    if (mp := _MPOS_RE.search(body)):
        st.mpos = (float(mp.group(1)), float(mp.group(2)), float(mp.group(3)))
    if (wp := _WPOS_RE.search(body)):
        st.wpos = (float(wp.group(1)), float(wp.group(2)), float(wp.group(3)))
    if (fs := _FS_RE.search(body)):
        st.feed = float(fs.group(1))
        st.spindle = float(fs.group(2))
    return st


@dataclass
class _Pending:
    line: str
    done: threading.Event = field(default_factory=threading.Event)
    response: str = ""
    ok: bool = False


class GrblController(QObject):
    """Threaded GRBL streamer with ok/error handshake and status polling.

    Signals emit on the controller's QObject thread context; connect with the
    default (queued) connection from a different thread.
    """

    log_tx          = pyqtSignal(str)
    log_rx          = pyqtSignal(str)
    status_changed  = pyqtSignal(object)   # GrblStatus
    connection_changed = pyqtSignal(bool)
    error_received  = pyqtSignal(str)
    alarm_received  = pyqtSignal(str)

    def __init__(self, status_poll_interval_s: float = 0.1,
                 ok_timeout_s: float = 5.0,
                 idle_timeout_s: float = 10.0,
                 parent: Optional[QObject] = None) -> None:
        super().__init__(parent)
        self._status_poll = status_poll_interval_s
        self._ok_timeout = ok_timeout_s
        self._idle_timeout = idle_timeout_s

        self._ser: Optional[serial.Serial] = None
        self._reader: Optional[threading.Thread] = None
        self._poller: Optional[threading.Thread] = None
        self._stop_flag = threading.Event()

        self._write_lock = threading.Lock()
        self._pending_lock = threading.Lock()
        self._pending: Optional[_Pending] = None

        self._status: GrblStatus = GrblStatus()
        self._status_lock = threading.Lock()

    # ---- connection -------------------------------------------------------

    @property
    def connected(self) -> bool:
        return self._ser is not None and self._ser.is_open

    def connect(self, port: str, baud: int = 115200) -> None:
        if self.connected:
            raise RuntimeError("GRBL already connected")
        try:
            self._ser = serial.Serial(port, baudrate=baud, timeout=0.1, write_timeout=2.0)
        except serial.SerialException as e:
            raise RuntimeError(f"Could not open GRBL port {port}: {e}") from e

        self._stop_flag.clear()
        self._reader = threading.Thread(target=self._read_loop, name="grbl-reader", daemon=True)
        self._poller = threading.Thread(target=self._poll_loop, name="grbl-poller", daemon=True)
        self._reader.start()
        self._poller.start()

        # GRBL emits a welcome banner on connect; give it a moment.
        time.sleep(0.2)
        self.connection_changed.emit(True)

    def disconnect(self) -> None:
        self._stop_flag.set()
        if self._reader and self._reader.is_alive():
            self._reader.join(timeout=1.0)
        if self._poller and self._poller.is_alive():
            self._poller.join(timeout=1.0)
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

    # ---- sending ----------------------------------------------------------

    def send_line(self, line: str, timeout: Optional[float] = None) -> tuple[bool, str]:
        """Send one G-code line, block until ok/error or timeout."""
        if not self.connected:
            raise RuntimeError("GRBL not connected")
        line = line.strip()
        if not line:
            return True, ""

        pending = _Pending(line=line)
        with self._write_lock:
            with self._pending_lock:
                self._pending = pending
            payload = (line + "\n").encode("ascii", errors="ignore")
            try:
                self._ser.write(payload)  # type: ignore[union-attr]
            except serial.SerialException as e:
                with self._pending_lock:
                    self._pending = None
                raise RuntimeError(f"GRBL write failed: {e}") from e
            self.log_tx.emit(line)

        if not pending.done.wait(timeout or self._ok_timeout):
            with self._pending_lock:
                if self._pending is pending:
                    self._pending = None
            return False, "timeout"
        return pending.ok, pending.response

    def send_realtime(self, byte: bytes) -> None:
        """Realtime command (?, !, ~, 0x18). Bypasses the line queue."""
        if not self.connected:
            return
        try:
            self._ser.write(byte)  # type: ignore[union-attr]
        except serial.SerialException:
            pass

    def request_status(self) -> None:
        self.send_realtime(b"?")

    def feed_hold(self) -> None:
        self.send_realtime(b"!")
        self.log_tx.emit("! (feed hold)")

    def cycle_start(self) -> None:
        self.send_realtime(b"~")
        self.log_tx.emit("~ (cycle start)")

    def soft_reset(self) -> None:
        self.send_realtime(b"\x18")
        self.log_tx.emit("Ctrl-X (soft reset)")
        with self._pending_lock:
            if self._pending:
                self._pending.response = "soft-reset"
                self._pending.ok = False
                self._pending.done.set()
                self._pending = None

    # ---- queries ----------------------------------------------------------

    @property
    def status(self) -> GrblStatus:
        with self._status_lock:
            return self._status

    def wait_for_idle(self, timeout: Optional[float] = None,
                      stop_event: Optional[threading.Event] = None) -> bool:
        """Block until status is Idle and velocity is zero. Sends a dwell first."""
        ok, _ = self.send_line("G4 P0", timeout=timeout or self._idle_timeout)
        if not ok:
            return False
        deadline = time.monotonic() + (timeout or self._idle_timeout)
        while time.monotonic() < deadline:
            if stop_event is not None and stop_event.is_set():
                return False
            self.request_status()
            time.sleep(self._status_poll)
            if self.status.is_stopped:
                return True
        return False

    # ---- internals --------------------------------------------------------

    def _read_loop(self) -> None:
        assert self._ser is not None
        buf = bytearray()
        while not self._stop_flag.is_set():
            try:
                chunk = self._ser.read(256)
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
        if line.startswith("<") and line.endswith(">"):
            st = parse_status(line)
            if st:
                with self._status_lock:
                    self._status = st
                self.status_changed.emit(st)
            return
        low = line.lower()
        if low == "ok":
            self._resolve_pending(ok=True, response="ok")
        elif low.startswith("error:"):
            self.error_received.emit(line)
            self._resolve_pending(ok=False, response=line)
        elif low.startswith("alarm"):
            self.alarm_received.emit(line)
            self._resolve_pending(ok=False, response=line)
        # else: informational ([MSG:...], [GC:...], welcome banner) — ignore

    def _resolve_pending(self, ok: bool, response: str) -> None:
        with self._pending_lock:
            if self._pending:
                self._pending.ok = ok
                self._pending.response = response
                self._pending.done.set()
                self._pending = None

    def _poll_loop(self) -> None:
        while not self._stop_flag.is_set():
            time.sleep(self._status_poll)
            if self.connected:
                self.request_status()
