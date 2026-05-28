from braille_app.controllers.grbl import parse_status


def test_parse_idle_status():
    s = parse_status("<Idle|MPos:1.000,2.000,3.000|FS:0,0>")
    assert s is not None
    assert s.state == "Idle"
    assert s.mpos == (1.0, 2.0, 3.0)
    assert s.feed == 0.0
    assert s.is_stopped


def test_parse_run_status_with_wpos():
    s = parse_status("<Run|MPos:1.000,2.000,3.000|FS:500,0|WCO:0.000,0.000,0.000>")
    assert s is not None
    assert s.state == "Run"
    assert s.feed == 500.0
    assert not s.is_stopped


def test_parse_status_garbage():
    assert parse_status("ok") is None
    assert parse_status("error:1") is None
    assert parse_status("") is None


def test_parse_status_with_wpos_field():
    s = parse_status("<Idle|WPos:-1.500,0.000,0.000|FS:0,0>")
    assert s is not None
    assert s.wpos == (-1.5, 0.0, 0.0)
    assert s.state == "Idle"
