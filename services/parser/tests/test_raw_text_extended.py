from app.parsers.raw_text import parse_raw_text


def test_parse_raw_text_warning_and_critical_levels() -> None:
    log = "2024-01-15T10:00:00Z WARNING module=Net something\n2024-01-15T10:00:01Z CRITICAL module=Core boom"
    events = parse_raw_text(log, "b1", "c1", "t1")
    levels = {e.level for e in events}
    assert "WARN" in levels
    assert "FATAL" in levels


def test_parse_raw_text_implicit_error_level() -> None:
    log = "2024-01-15T10:00:00Z something exception occurred in service"
    events = parse_raw_text(log, "b1", "c1", "t1")
    assert any(e.level == "ERROR" for e in events)


def test_parse_raw_text_stack_without_timestamp_prefix() -> None:
    log = "  at com.example.Service.run(Service.java:10)"
    events = parse_raw_text(log, "b1", "c1", "t1")
    assert events == [] or events[0].structured_fields.get("stack_lines")
