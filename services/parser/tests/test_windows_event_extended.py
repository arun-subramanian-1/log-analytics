from app.parsers.windows_event import parse_windows_event_json


def test_skips_blank_lines() -> None:
    content = "\n\n"
    assert parse_windows_event_json(content, "b1", "c1", "t1") == []


def test_skips_invalid_json_lines() -> None:
    content = "not json\n"
    assert parse_windows_event_json(content, "b1", "c1", "t1") == []


def test_parses_numeric_level_and_missing_timestamp() -> None:
    content = '{"Level": 3, "ProviderName": "App", "Message": "warn"}'
    events = parse_windows_event_json(content, "b1", "c1", "t1")
    assert len(events) == 1
    assert events[0].level == "WARN"


def test_parses_string_level() -> None:
    content = '{"level": "debug", "message": "trace", "timestamp": "bad-ts"}'
    events = parse_windows_event_json(content, "b1", "c1", "t1")
    assert events[0].level == "DEBUG"
