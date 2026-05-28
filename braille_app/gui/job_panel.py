from __future__ import annotations

from typing import Optional

from PyQt6.QtCore import pyqtSignal
from PyQt6.QtWidgets import (
    QFileDialog,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)


class JobPanel(QGroupBox):
    file_loaded = pyqtSignal(str)
    start_requested = pyqtSignal()
    pause_requested = pyqtSignal()
    resume_requested = pyqtSignal()
    stop_requested = pyqtSignal()

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__("Job", parent)

        outer = QVBoxLayout(self)

        file_row = QHBoxLayout()
        self.load_btn = QPushButton("Load G-code...")
        self.load_btn.clicked.connect(self._on_load)
        file_row.addWidget(self.load_btn)

        self.file_label = QLabel("No file loaded")
        self.file_label.setStyleSheet("color: #666;")
        file_row.addWidget(self.file_label, 1)
        outer.addLayout(file_row)

        self.progress = QProgressBar()
        self.progress.setFormat("Line %v of %m")
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        outer.addWidget(self.progress)

        controls = QHBoxLayout()
        self.start_btn = QPushButton("Start")
        self.pause_btn = QPushButton("Pause")
        self.resume_btn = QPushButton("Resume")
        self.stop_btn = QPushButton("Stop")

        self.start_btn.setStyleSheet("background-color: #2e7d32; color: white; font-weight: bold; padding: 6px;")
        self.pause_btn.setStyleSheet("background-color: #f9a825; color: white; font-weight: bold; padding: 6px;")
        self.resume_btn.setStyleSheet("background-color: #1565c0; color: white; font-weight: bold; padding: 6px;")
        self.stop_btn.setStyleSheet("background-color: #c62828; color: white; font-weight: bold; padding: 6px;")

        self.start_btn.clicked.connect(self.start_requested)
        self.pause_btn.clicked.connect(self.pause_requested)
        self.resume_btn.clicked.connect(self.resume_requested)
        self.stop_btn.clicked.connect(self.stop_requested)

        for btn in (self.start_btn, self.pause_btn, self.resume_btn, self.stop_btn):
            controls.addWidget(btn)
        outer.addLayout(controls)

        self.state_label = QLabel("State: idle")
        self.state_label.setStyleSheet("font-weight: bold;")
        outer.addWidget(self.state_label)

        self._apply_state("idle")

    def _on_load(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Load G-code",
            "",
            "G-code (*.gcode *.nc *.tap *.ngc *.txt);;All files (*)",
        )
        if path:
            self.file_label.setText(path)
            self.file_loaded.emit(path)

    def update_progress(self, current: int, total: int) -> None:
        if total <= 0:
            self.progress.setRange(0, 1)
            self.progress.setValue(0)
        else:
            self.progress.setRange(0, total)
            self.progress.setValue(current)

    def set_state(self, state: str) -> None:
        self.state_label.setText(f"State: {state}")
        self._apply_state(state)

    def _apply_state(self, state: str) -> None:
        running = state == "running"
        paused = state == "paused"
        aborting = state == "aborting"
        idle = state in ("idle", "error")

        self.start_btn.setEnabled(idle)
        self.pause_btn.setEnabled(running)
        self.resume_btn.setEnabled(paused)
        self.stop_btn.setEnabled(running or paused or aborting)
        self.load_btn.setEnabled(idle)
