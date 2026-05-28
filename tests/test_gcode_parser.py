from braille_app.gcode.parser import parse_program


def test_skips_blank_and_comment_only_lines():
    src = ["", "   ", "(comment only)", "; just a note"]
    assert parse_program(src) == []


def test_recognises_standalone_punch_marker():
    src = ["G0 X1 Y1", "; PUNCH", "G0 X2 Y1", "; PUNCH"]
    p = parse_program(src)
    assert [(j.gcode, j.punch) for j in p] == [
        ("G0 X1 Y1", False),
        ("", True),
        ("G0 X2 Y1", False),
        ("", True),
    ]


def test_recognises_inline_punch_marker():
    src = ["G0 X1 Y1 ; PUNCH"]
    p = parse_program(src)
    assert len(p) == 1
    assert p[0].gcode == "G0 X1 Y1"
    assert p[0].punch is True


def test_strips_paren_comments():
    src = ["G0 X1 Y1 (move here)"]
    p = parse_program(src)
    assert p[0].gcode == "G0 X1 Y1"
    assert p[0].punch is False


def test_custom_marker():
    src = ["G0 X0", "M62"]
    p = parse_program(src, punch_marker="M62")
    assert p[1].punch is True
    assert p[1].gcode == ""


def test_case_insensitive_marker():
    p = parse_program(["G0 X0 ; punch"])
    assert p[0].punch is True
