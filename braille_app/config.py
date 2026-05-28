from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class GrblConfig:
    baud: int = 115200
    status_poll_interval_s: float = 0.1
    idle_timeout_s: float = 10.0
    ok_timeout_s: float = 5.0


@dataclass
class ArduinoConfig:
    baud: int = 9600
    punch_timeout_s: float = 3.0
    handshake_timeout_s: float = 5.0


@dataclass
class ServoConfig:
    punch_angle_deg: int = 90
    retract_angle_deg: int = 0
    punch_dwell_ms: int = 80


@dataclass
class GcodeConfig:
    punch_marker: str = "; PUNCH"
    strip_comments_to_grbl: bool = True


@dataclass
class BrailleConfig:
    dot_spacing_mm: float = 2.5
    char_spacing_mm: float = 6.0
    line_spacing_mm: float = 10.0
    feed_rate_mm_per_min: int = 1500


@dataclass
class AppConfig:
    grbl: GrblConfig = field(default_factory=GrblConfig)
    arduino: ArduinoConfig = field(default_factory=ArduinoConfig)
    servo: ServoConfig = field(default_factory=ServoConfig)
    gcode: GcodeConfig = field(default_factory=GcodeConfig)
    braille: BrailleConfig = field(default_factory=BrailleConfig)

    @classmethod
    def load(cls, path: str | Path) -> "AppConfig":
        data: dict[str, Any] = json.loads(Path(path).read_text())
        return cls(
            grbl=GrblConfig(**data.get("grbl", {})),
            arduino=ArduinoConfig(**data.get("arduino", {})),
            servo=ServoConfig(**data.get("servo", {})),
            gcode=GcodeConfig(**data.get("gcode", {})),
            braille=BrailleConfig(**data.get("braille", {})),
        )

    @classmethod
    def load_or_default(cls, path: str | Path) -> "AppConfig":
        p = Path(path)
        return cls.load(p) if p.exists() else cls()
