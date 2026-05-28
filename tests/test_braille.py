from braille_app.config import BrailleConfig
from braille_app.gcode.braille import text_to_dot_positions, text_to_gcode


def test_single_letter_a_yields_one_dot_at_origin():
    cfg = BrailleConfig()
    pts = text_to_dot_positions("a", cfg)
    assert pts == [(0.0, 0.0)]


def test_letter_b_yields_two_dots_vertically_stacked():
    cfg = BrailleConfig(dot_spacing_mm=2.5)
    pts = text_to_dot_positions("b", cfg)
    assert pts == [(0.0, 0.0), (0.0, 2.5)]


def test_space_advances_cursor_but_emits_no_dots():
    cfg = BrailleConfig()
    pts = text_to_dot_positions("a a", cfg)
    expected_third_a_x = 2 * cfg.char_spacing_mm
    assert pts[0] == (0.0, 0.0)
    assert pts[-1] == (expected_third_a_x, 0.0)


def test_text_to_gcode_emits_punch_markers():
    cfg = BrailleConfig()
    program = text_to_gcode("a", cfg, punch_marker="; PUNCH")
    assert "; PUNCH" in program.lines
    assert any(line.startswith("G0 X") for line in program.lines)
