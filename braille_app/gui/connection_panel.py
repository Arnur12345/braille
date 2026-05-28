from __future__ import annotations

from typing import Optional

import serial.tools.list_ports
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


_GRBL_BAUDS = [9600, 19200, 38400, 57600, 115200, 230400]
_ARDUINO_BAUDS = [9600, 19200, 38400, 57600, 115200]


class _PortRow(QWidget):
    connect_requested = pyqtSignal(str, int)
    disconnect_requested = pyqtSignal()

    def __init__(self, label: str, bauds: list[int], default_baud: int,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._connected = False

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        layout.addWidget(QLabel(label))

        self.port_combo = QComboBox()
        self.port_combo.setMinimumWidth(180)
        layout.addWidget(self.port_combo, 1)

        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.clicked.connect(self.refresh_ports)
        layout.addWidget(self.refresh_btn)

        self.baud_combo = QComboBox()
        for b in bauds:
            self.baud_combo.addItem(str(b), b)
        idx = self.baud_combo.findData(default_baud)
        if idx >= 0:
            self.baud_combo.setCurrentIndex(idx)
        layout.addWidget(self.baud_combo)

        self.toggle_btn = QPushButton("Connect")
        self.toggle_btn.clicked.connect(self._on_toggle)
        layout.addWidget(self.toggle_btn)

        self.refresh_ports()
        self._apply_style()

    def refresh_ports(self) -> None:
        current = self.port_combo.currentText()
        self.port_combo.clear()
        for p in serial.tools.list_ports.comports():
            label = f"{p.device}"
            if p.description and p.description != "n/a":
                label = f"{p.device} - {p.description}"
            self.port_combo.addItem(label, p.device)
        if current:
            idx = self.port_combo.findText(current)
            if idx >= 0:
                self.port_combo.setCurrentIndex(idx)

    def _on_toggle(self) -> None:
        if self._connected:
            self.disconnect_requested.emit()
        else:
            port = self.port_combo.currentData()
            if not port:
                QMessageBox.warning(self, "No port", "Select a serial port first.")
                return
            baud = int(self.baud_combo.currentData())
            self.toggle_btn.setEnabled(False)
            self.connect_requested.emit(port, baud)

    def set_connected(self, connected: bool) -> None:
        self._connected = connected
        self.toggle_btn.setEnabled(True)
        self.toggle_btn.setText("Disconnect" if connected else "Connect")
        self.port_combo.setEnabled(not connected)
        self.baud_combo.setEnabled(not connected)
        self.refresh_btn.setEnabled(not connected)
        self._apply_style()

    def _apply_style(self) -> None:
        if self._connected:
            self.toggle_btn.setStyleSheet(
                "background-color: #2e7d32; color: white; font-weight: bold; padding: 4px 12px;"
            )
        else:
            self.toggle_btn.setStyleSheet(
                "background-color: #455a64; color: white; font-weight: bold; padding: 4px 12px;"
            )


class ConnectionPanel(QGroupBox):
    grbl_connect_requested = pyqtSignal(str, int)
    grbl_disconnect_requested = pyqtSignal()
    arduino_connect_requested = pyqtSignal(str, int)
    arduino_disconnect_requested = pyqtSignal()

    def __init__(self, grbl_baud: int = 115200, arduino_baud: int = 9600,
                 parent: Optional[QWidget] = None) -> None:
        super().__init__("Connections", parent)

        layout = QVBoxLayout(self)

        self._grbl_row = _PortRow("GRBL", _GRBL_BAUDS, grbl_baud)
        self._grbl_row.connect_requested.connect(self.grbl_connect_requested)
        self._grbl_row.disconnect_requested.connect(self.grbl_disconnect_requested)
        layout.addWidget(self._grbl_row)

        self._arduino_row = _PortRow("Arduino", _ARDUINO_BAUDS, arduino_baud)
        self._arduino_row.connect_requested.connect(self.arduino_connect_requested)
        self._arduino_row.disconnect_requested.connect(self.arduino_disconnect_requested)
        layout.addWidget(self._arduino_row)

    def set_grbl_connected(self, connected: bool) -> None:
        self._grbl_row.set_connected(connected)

    def set_arduino_connected(self, connected: bool) -> None:
        self._arduino_row.set_connected(connected)

    def reset_grbl_button(self) -> None:
        self._grbl_row.set_connected(False)

    def reset_arduino_button(self) -> None:
        self._arduino_row.set_connected(False)

    def show_error(self, message: str) -> None:
        QMessageBox.critical(self, "Connection error", message)
