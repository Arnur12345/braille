from __future__ import annotations

import argparse
import signal
import sys
from pathlib import Path

from PyQt6.QtCore import QTimer
from PyQt6.QtWidgets import QApplication

from .config import AppConfig
from .gui.main_window import MainWindow


def main() -> int:
    parser = argparse.ArgumentParser(prog="braille-app",
                                     description="Braille embosser controller")
    parser.add_argument("--config", default="config.json",
                        help="Path to config JSON (default: config.json next to cwd)")
    args = parser.parse_args()

    cfg = AppConfig.load_or_default(Path(args.config))

    app = QApplication(sys.argv)
    app.setApplicationName("Braille Embosser Controller")

    # Let Python service SIGINT while the Qt event loop is running.
    signal.signal(signal.SIGINT, lambda *_: app.quit())
    _signal_pump = QTimer()
    _signal_pump.start(200)
    _signal_pump.timeout.connect(lambda: None)

    win = MainWindow(cfg)
    win.resize(1100, 750)
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
