"""Text -> Grade-1 Braille -> G-code generator.

This is a scaffold: it exposes the interface and emits valid output for a
small ASCII subset so the rest of the app can be wired and tested. A full
Grade-1 (and later Grade-2) translator will replace _CHAR_TO_DOTS later.

Braille cell layout (standard, dots 1..6):

    1 4
    2 5
    3 6

X grows rightward, Y grows downward (so dot1 is at the top-left of the cell).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from ..config import BrailleConfig


# Minimal Grade-1 mapping (a-j only as a smoke test). Expand later.
_CHAR_TO_DOTS: dict[str, frozenset[int]] = {
    "a": frozenset({1}),
    "b": frozenset({1, 2}),
    "c": frozenset({1, 4}),
    "d": frozenset({1, 4, 5}),
    "e": frozenset({1, 5}),
    "f": frozenset({1, 2, 4}),
    "g": frozenset({1, 2, 4, 5}),
    "h": frozenset({1, 2, 5}),
    "i": frozenset({2, 4}),
    "j": frozenset({2, 4, 5}),
    " ": frozenset(),
}


# (col, row) offsets for each of the six dots within a cell.
# col 0 = left column, col 1 = right column.
# row 0 = top, row 1 = middle, row 2 = bottom.
_DOT_CELL_POS: dict[int, tuple[int, int]] = {
    1: (0, 0), 4: (1, 0),
    2: (0, 1), 5: (1, 1),
    3: (0, 2), 6: (1, 2),
}


@dataclass
class BrailleProgram:
    lines: list[str]      # the full g-code program

    def text(self) -> str:
        return "\n".join(self.lines) + "\n"


def text_to_dot_positions(text: str, cfg: BrailleConfig) -> list[tuple[float, float]]:
    """Convert text to a list of (x, y) mm coordinates, one per dot."""
    out: list[tuple[float, float]] = []
    x_cursor = 0.0
    y_cursor = 0.0
    for ch in text:
        if ch == "\n":
            x_cursor = 0.0
            y_cursor += cfg.line_spacing_mm
            continue
        dots = _CHAR_TO_DOTS.get(ch.lower())
        if dots is None:
            # Unknown char — skip; full translator will handle later.
            x_cursor += cfg.char_spacing_mm
            continue
        for dot in sorted(dots):
            col, row = _DOT_CELL_POS[dot]
            out.append((
                x_cursor + col * cfg.dot_spacing_mm,
                y_cursor + row * cfg.dot_spacing_mm,
            ))
        x_cursor += cfg.char_spacing_mm
    return out


def positions_to_gcode(points: Iterable[tuple[float, float]],
                       cfg: BrailleConfig,
                       punch_marker: str = "; PUNCH") -> BrailleProgram:
    lines = [
        "G21",                                    # millimetres
        "G90",                                    # absolute coords
        f"F{cfg.feed_rate_mm_per_min}",
    ]
    for x, y in points:
        lines.append(f"G0 X{x:.3f} Y{y:.3f}")
        lines.append(punch_marker)
    lines.append("G0 X0 Y0")
    return BrailleProgram(lines=lines)


def text_to_gcode(text: str,
                  cfg: BrailleConfig,
                  punch_marker: str = "; PUNCH") -> BrailleProgram:
    return positions_to_gcode(text_to_dot_positions(text, cfg), cfg, punch_marker)
