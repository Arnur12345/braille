from __future__ import annotations

from pathlib import Path
from typing import Optional

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QAction
from PyQt6.QtWidgets import (
    QMainWindow,
    QMessageBox,
    QPushButton,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from ..config import AppConfig
from ..controllers.arduino import ArduinoController
from ..controllers.grbl import GrblController
from ..coordinator import JobRunner
from ._worker import run_in_background
from .connection_panel import ConnectionPanel
from .jog_panel import JogPanel
from .job_panel import JobPanel
from .log_console import LogConsole


class MainWindow(QMainWindow):
    def __init__(self, cfg: AppConfig, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Braille Embosser Controller")
        self.resize(1200, 800)

        self.cfg = cfg

        self.grbl = GrblController(
            status_poll_interval_s=cfg.grbl.status_poll_interval_s,
            ok_timeout_s=cfg.grbl.ok_timeout_s,
            idle_timeout_s=cfg.grbl.idle_timeout_s,
        )
        self.arduino = ArduinoController(
            punch_timeout_s=cfg.arduino.punch_timeout_s,
            handshake_timeout_s=cfg.arduino.handshake_timeout_s,
        )
        self.job_runner = JobRunner(self.grbl, self.arduino, cfg)

        self._build_toolbar()
        self._build_central()
        self._wire_signals()

    # ---- layout -----------------------------------------------------------

    def _build_toolbar(self) -> None:
        toolbar = QToolBar("Main")
        toolbar.setMovable(False)
        self.addToolBar(Qt.ToolBarArea.TopToolBarArea, toolbar)

        self.estop_btn = QPushButton("EMERGENCY STOP")
        self.estop_btn.setMinimumHeight(48)
        self.estop_btn.setStyleSheet(
            "background-color: #b71c1c; color: white; font-size: 18px; "
            "font-weight: bold; padding: 6px 24px; border-radius: 4px;"
        )
        self.estop_btn.clicked.connect(self._on_estop)
        toolbar.addWidget(self.estop_btn)

    def _build_central(self) -> None:
        central = QWidget()
        layout = QVBoxLayout(central)

        self.connection_panel = ConnectionPanel(
            grbl_baud=self.cfg.grbl.baud,
            arduino_baud=self.cfg.arduino.baud,
        )
        layout.addWidget(self.connection_panel)

        self.jog_panel = JogPanel(default_feed=self.cfg.braille.feed_rate_mm_per_min)
        layout.addWidget(self.jog_panel)

        self.job_panel = JobPanel()
        layout.addWidget(self.job_panel)

        self.log_console = LogConsole()
        layout.addWidget(self.log_console, 1)

        self.setCentralWidget(central)

    # ---- wiring -----------------------------------------------------------

    def _wire_signals(self) -> None:
        self.connection_panel.grbl_connect_requested.connect(self._connect_grbl)
        self.connection_panel.grbl_disconnect_requested.connect(self._disconnect_grbl)
        self.connection_panel.arduino_connect_requested.connect(self._connect_arduino)
        self.connection_panel.arduino_disconnect_requested.connect(self._disconnect_arduino)

        self.grbl.log_tx.connect(self.log_console.grbl_tx)
        self.grbl.log_rx.connect(self.log_console.grbl_rx)
        self.grbl.error_received.connect(lambda m: self.log_console.grbl_info(f"ERROR: {m}"))
        self.grbl.alarm_received.connect(lambda m: self.log_console.grbl_info(f"ALARM: {m}"))
        self.grbl.connection_changed.connect(self.connection_panel.set_grbl_connected)
        self.grbl.status_changed.connect(self.jog_panel.update_status)

        self.arduino.log_tx.connect(self.log_console.arduino_tx)
        self.arduino.log_rx.connect(self.log_console.arduino_rx)
        self.arduino.error_received.connect(lambda m: self.log_console.arduino_info(f"ERROR: {m}"))
        self.arduino.connection_changed.connect(self.connection_panel.set_arduino_connected)

        self.jog_panel.jog_requested.connect(self._on_jog)
        self.jog_panel.set_zero_requested.connect(self._on_set_zero)
        self.jog_panel.home_requested.connect(self._on_home)
        self.jog_panel.unlock_requested.connect(self._on_unlock)
        self.jog_panel.test_punch_requested.connect(self._on_test_punch)
        self.jog_panel.stop_punch_requested.connect(self._on_stop_punch)

        self.job_panel.file_loaded.connect(self._on_file_loaded)
        self.job_panel.start_requested.connect(self.job_runner.start)
        self.job_panel.pause_requested.connect(self.job_runner.pause)
        self.job_panel.resume_requested.connect(self.job_runner.resume)
        self.job_panel.stop_requested.connect(self.job_runner.abort)

        self.job_runner.progress.connect(self.job_panel.update_progress)
        self.job_runner.state_changed.connect(self.job_panel.set_state)
        self.job_runner.log_message.connect(self.log_console.grbl_info)
        self.job_runner.job_finished.connect(self._on_job_finished)

    # ---- connection handlers ----------------------------------------------

    def _connect_grbl(self, port: str, baud: int) -> None:
        run_in_background(
            self.grbl.connect, port, baud,
            on_error=self._on_grbl_connect_error,
        )

    def _disconnect_grbl(self) -> None:
        run_in_background(self.grbl.disconnect)

    def _connect_arduino(self, port: str, baud: int) -> None:
        def do_connect() -> None:
            self.arduino.connect(port, baud)
            if not self.arduino.push_stepper_config(self.cfg.stepper):
                self.log_console.arduino_info("Warning: stepper config push failed")
        run_in_background(
            do_connect,
            on_error=self._on_arduino_connect_error,
        )

    def _disconnect_arduino(self) -> None:
        run_in_background(self.arduino.disconnect)

    def _on_grbl_connect_error(self, msg: str) -> None:
        self.connection_panel.reset_grbl_button()
        self.connection_panel.show_error(f"GRBL: {msg}")

    def _on_arduino_connect_error(self, msg: str) -> None:
        self.connection_panel.reset_arduino_button()
        self.connection_panel.show_error(f"Arduino: {msg}")

    # ---- jog / manual -----------------------------------------------------

    def _on_jog(self, dx: float, dy: float, feed: float) -> None:
        if not self.grbl.connected:
            self.log_console.grbl_info("Cannot jog: GRBL not connected")
            return

        def do_jog() -> None:
            self.grbl.send_line(f"G91 G0 X{dx:.3f} Y{dy:.3f} F{feed:.0f}")
            self.grbl.send_line("G90")

        run_in_background(do_jog, on_error=lambda m: self.log_console.grbl_info(f"Jog error: {m}"))

    def _on_set_zero(self) -> None:
        if not self.grbl.connected:
            self.log_console.grbl_info("Cannot zero: GRBL not connected")
            return
        run_in_background(
            self.grbl.send_line, "G10 L20 P1 X0 Y0",
            on_error=lambda m: self.log_console.grbl_info(f"Set zero error: {m}"),
        )

    def _on_home(self) -> None:
        if not self.grbl.connected:
            self.log_console.grbl_info("Cannot home: GRBL not connected")
            return
        run_in_background(
            self.grbl.send_line, "$H",
            on_error=lambda m: self.log_console.grbl_info(f"Home error: {m}"),
        )

    def _on_unlock(self) -> None:
        if not self.grbl.connected:
            self.log_console.grbl_info("Cannot unlock: GRBL not connected")
            return
        run_in_background(
            self.grbl.send_line, "$X",
            on_error=lambda m: self.log_console.grbl_info(f"Unlock error: {m}"),
        )

    def _on_test_punch(self) -> None:
        if not self.arduino.connected:
            self.log_console.arduino_info("Cannot punch: Arduino not connected")
            return
        run_in_background(
            self.arduino.punch,
            on_error=lambda m: self.log_console.arduino_info(f"Punch error: {m}"),
        )

    def _on_stop_punch(self) -> None:
        if not self.arduino.connected:
            self.log_console.arduino_info("Cannot stop: Arduino not connected")
            return
        self.arduino.stop()  # fire-and-forget, safe from GUI thread

    # ---- job handlers -----------------------------------------------------

    def _on_file_loaded(self, path: str) -> None:
        try:
            text = Path(path).read_text(encoding="utf-8", errors="replace")
        except OSError as e:
            QMessageBox.critical(self, "Load failed", str(e))
            return
        lines = text.splitlines()
        self.job_runner.load_program(lines)
        self.job_panel.update_progress(0, len(lines))
        self.log_console.grbl_info(f"Loaded {len(lines)} lines from {path}")

    def _on_job_finished(self, success: bool, message: str) -> None:
        title = "Job finished" if success else "Job failed"
        self.log_console.grbl_info(f"{title}: {message}")
        QMessageBox.information(self, title, message)

    # ---- emergency stop ---------------------------------------------------

    def _on_estop(self) -> None:
        def do_estop() -> None:
            try:
                self.grbl.soft_reset()
            except Exception:
                pass
            try:
                if self.arduino.connected:
                    self.arduino.stop()
            except Exception:
                pass
            try:
                self.job_runner.abort()
            except Exception:
                pass

        run_in_background(do_estop)
        QMessageBox.warning(
            self,
            "Emergency Stop",
            "Emergency stop triggered. GRBL has been soft-reset, the needle retracted, "
            "and the job aborted. Reconnect or re-home before resuming.",
        )

    # ---- shutdown ---------------------------------------------------------

    def closeEvent(self, event) -> None:  # noqa: N802
        try:
            self.job_runner.abort()
        except Exception:
            pass
        try:
            if self.grbl.connected:
                self.grbl.disconnect()
        except Exception:
            pass
        try:
            if self.arduino.connected:
                self.arduino.disconnect()
        except Exception:
            pass
        super().closeEvent(event)
