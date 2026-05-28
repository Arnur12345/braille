import json
from pathlib import Path

from braille_app.config import AppConfig


def test_load_or_default_returns_defaults_when_file_missing(tmp_path: Path):
    cfg = AppConfig.load_or_default(tmp_path / "nope.json")
    assert cfg.grbl.baud == 115200
    assert cfg.gcode.punch_marker == "; PUNCH"


def test_load_overrides_subset_of_fields(tmp_path: Path):
    p = tmp_path / "c.json"
    p.write_text(json.dumps({"grbl": {"baud": 57600}}))
    cfg = AppConfig.load(p)
    assert cfg.grbl.baud == 57600
    # untouched defaults preserved
    assert cfg.arduino.baud == 9600
    assert cfg.servo.punch_angle_deg == 90
