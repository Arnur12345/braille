from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable, Optional


_COMMENT_PAREN = re.compile(r"\([^)]*\)")
_COMMENT_SEMI  = re.compile(r";.*$")


@dataclass(frozen=True)
class JobLine:
    """A single line of a streaming job program.

    `gcode` is what gets sent to GRBL (may be empty for marker-only lines).
    `punch` is True when this line is a punch trigger.
    `raw`   is the original source line (for the log).
    """
    gcode: str
    punch: bool
    raw: str


def _strip_comments(line: str) -> str:
    return _COMMENT_SEMI.sub("", _COMMENT_PAREN.sub("", line)).strip()


def parse_program(source: Iterable[str], punch_marker: str = "; PUNCH") -> list[JobLine]:
    """Parse a g-code program into JobLines, recognising punch markers.

    Recognised punch triggers (case-insensitive, leading whitespace OK):
      - a line equal to the punch_marker string (e.g. "; PUNCH")
      - a line containing the punch_marker as a trailing comment after a move
        (e.g. "G0 X1 Y2 ; PUNCH" -> move first, then punch)
    """
    marker_norm = punch_marker.strip().lower()
    out: list[JobLine] = []
    for raw_line in source:
        raw = raw_line.rstrip("\r\n")
        stripped = raw.strip()
        if not stripped:
            continue

        lower = stripped.lower()
        if lower == marker_norm:
            out.append(JobLine(gcode="", punch=True, raw=raw))
            continue

        punch = marker_norm in lower
        code = _strip_comments(stripped)
        if not code and not punch:
            continue
        out.append(JobLine(gcode=code, punch=punch, raw=raw))
    return out


def load_program_file(path: str, punch_marker: str = "; PUNCH") -> list[JobLine]:
    with open(path, "r", encoding="utf-8") as f:
        return parse_program(f, punch_marker=punch_marker)
