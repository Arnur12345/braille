from __future__ import annotations

from typing import Optional

from PyQt6.QtGui import QColor, QFont, QTextCharFormat, QTextCursor
from PyQt6.QtWidgets import (
    QGroupBox,
    QHBoxLayout,
    QPlainTextEdit,
    QVBoxLayout,
    QWidget,
)


_MAX_LINES = 2000

_TX_COLOR = QColor("#1565c0")
_RX_COLOR = QColor("#2e7d32")
_INFO_COLOR = QColor("#6a1b9a")


class _LogPane(QGroupBox):
    def __init__(self, title: str, parent: Optional[QWidget] = None) -> None:
        super().__init__(title, parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 12, 4, 4)

        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        self.view.setMaximumBlockCount(_MAX_LINES)
        font = QFont("Menlo")
        font.setStyleHint(QFont.StyleHint.Monospace)
        font.setPointSize(10)
        self.view.setFont(font)
        layout.addWidget(self.view)

    def append(self, prefix: str, text: str, color: QColor) -> None:
        cursor = self.view.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)
        fmt = QTextCharFormat()
        fmt.setForeground(color)
        cursor.insertText(f"{prefix} {text}\n", fmt)
        scroll = self.view.verticalScrollBar()
        scroll.setValue(scroll.maximum())


class LogConsole(QGroupBox):
    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__("Log", parent)
        layout = QHBoxLayout(self)

        self._grbl_pane = _LogPane("GRBL")
        self._arduino_pane = _LogPane("Arduino")

        layout.addWidget(self._grbl_pane, 1)
        layout.addWidget(self._arduino_pane, 1)

    def grbl_tx(self, line: str) -> None:
        self._grbl_pane.append(">>", line, _TX_COLOR)

    def grbl_rx(self, line: str) -> None:
        self._grbl_pane.append("<<", line, _RX_COLOR)

    def grbl_info(self, line: str) -> None:
        self._grbl_pane.append("--", line, _INFO_COLOR)

    def arduino_tx(self, line: str) -> None:
        self._arduino_pane.append(">>", line, _TX_COLOR)

    def arduino_rx(self, line: str) -> None:
        self._arduino_pane.append("<<", line, _RX_COLOR)

    def arduino_info(self, line: str) -> None:
        self._arduino_pane.append("--", line, _INFO_COLOR)
