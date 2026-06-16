from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import Qt, pyqtSignal
from PyQt6.QtWidgets import (
    QComboBox,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from ..controllers.grbl import GrblStatus


class JogPanel(QGroupBox):
    jog_requested = pyqtSignal(float, float, float)
    set_zero_requested = pyqtSignal()
    home_requested = pyqtSignal()
    unlock_requested = pyqtSignal()
    test_punch_requested = pyqtSignal()
    stop_punch_requested = pyqtSignal()

    def __init__(self, default_feed: int = 1500, parent: Optional[QWidget] = None) -> None:
        super().__init__("Jog / Manual", parent)

        outer = QVBoxLayout(self)

        controls = QHBoxLayout()
        controls.addWidget(QLabel("Step (mm):"))
        self.step_combo = QComboBox()
        for s in (0.1, 1.0, 10.0):
            self.step_combo.addItem(str(s), s)
        self.step_combo.setCurrentIndex(1)
        controls.addWidget(self.step_combo)

        controls.addWidget(QLabel("Feed:"))
        self.feed_spin = QSpinBox()
        self.feed_spin.setRange(1, 10000)
        self.feed_spin.setSingleStep(50)
        self.feed_spin.setValue(default_feed)
        controls.addWidget(self.feed_spin)
        controls.addStretch(1)
        outer.addLayout(controls)

        grid = QGridLayout()
        grid.setSpacing(6)

        self.y_plus = QPushButton("Y+")
        self.y_minus = QPushButton("Y-")
        self.x_plus = QPushButton("X+")
        self.x_minus = QPushButton("X-")

        for btn in (self.y_plus, self.y_minus, self.x_plus, self.x_minus):
            btn.setMinimumSize(60, 40)

        grid.addWidget(self.y_plus, 0, 1)
        grid.addWidget(self.x_minus, 1, 0)
        grid.addWidget(self.x_plus, 1, 2)
        grid.addWidget(self.y_minus, 2, 1)

        outer.addLayout(grid)

        self.y_plus.clicked.connect(lambda: self._emit_jog(0.0, +1.0))
        self.y_minus.clicked.connect(lambda: self._emit_jog(0.0, -1.0))
        self.x_plus.clicked.connect(lambda: self._emit_jog(+1.0, 0.0))
        self.x_minus.clicked.connect(lambda: self._emit_jog(-1.0, 0.0))

        actions = QHBoxLayout()
        self.zero_btn = QPushButton("Set Zero")
        self.zero_btn.clicked.connect(self.set_zero_requested)
        actions.addWidget(self.zero_btn)

        self.home_btn = QPushButton("Home ($H)")
        self.home_btn.clicked.connect(self.home_requested)
        actions.addWidget(self.home_btn)

        self.unlock_btn = QPushButton("Unlock ($X)")
        self.unlock_btn.setToolTip("Clear GRBL alarm state (e.g. after error:9)")
        self.unlock_btn.clicked.connect(self.unlock_requested)
        actions.addWidget(self.unlock_btn)

        self.punch_btn = QPushButton("Test Punch")
        self.punch_btn.setStyleSheet("background-color: #ef6c00; color: white; font-weight: bold;")
        self.punch_btn.clicked.connect(self.test_punch_requested)
        actions.addWidget(self.punch_btn)

        self.stop_punch_btn = QPushButton("Stop Punch")
        self.stop_punch_btn.setStyleSheet("background-color: #757575; color: white; font-weight: bold;")
        self.stop_punch_btn.clicked.connect(self.stop_punch_requested)
        actions.addWidget(self.stop_punch_btn)

        outer.addLayout(actions)

        self.status_label = QLabel("State: -    MPos: (-, -, -)    Feed: -")
        self.status_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.status_label.setStyleSheet("font-family: monospace;")
        outer.addWidget(self.status_label)

    def _emit_jog(self, sign_x: float, sign_y: float) -> None:
        step = float(self.step_combo.currentData())
        feed = float(self.feed_spin.value())
        self.jog_requested.emit(sign_x * step, sign_y * step, feed)

    def update_status(self, status: GrblStatus) -> None:
        mx, my, mz = status.mpos
        self.status_label.setText(
            f"State: {status.state:<6}  MPos: ({mx:8.3f}, {my:8.3f}, {mz:8.3f})  Feed: {status.feed:.0f}"
        )
