from app.parsers.raw_text import _parse_timestamp, parse_raw_text


def test_parse_timestamp_invalid_returns_none() -> None:
    assert _parse_timestamp("not-a-timestamp") is None


def test_parse_raw_text_blank_line_flushes() -> None:
    log = "2024-01-15T10:00:00Z INFO first line\n\n2024-01-15T10:00:01Z WARN second"
    events = parse_raw_text(log, "b1", "c1", "t1")
    assert len(events) >= 2


def test_parse_raw_text_timestamp_boundary_flush() -> None:
    log = (
        "2024-01-15T10:00:00Z INFO line one\n"
        "continuation\n"
        "2024-01-15T10:00:05Z ERROR module=X error_code=E1 boom"
    )
    events = parse_raw_text(log, "b1", "c1", "t1")
    assert any(e.error_code == "E1" for e in events)


def test_parse_raw_text_stack_only_lines() -> None:
    log = "  at com.example.App.run(App.java:10)\n  at com.example.Main.main(Main.java:5)"
    events = parse_raw_text(log, "b1", "c1", "t1")
    assert events == []
