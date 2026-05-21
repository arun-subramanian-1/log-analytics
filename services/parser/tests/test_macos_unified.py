from app.parsers.macos_unified import parse_macos_unified


def test_parse_macos_unified_array_json() -> None:
    content = '[{"timestamp": "2024-01-15T10:00:00Z", "messageType": "error", "eventMessage": "disk full"}]'
    events = parse_macos_unified(content, "b1", "c1", "t1")
    assert len(events) == 1
    assert events[0].level == "ERROR"
    assert "disk full" in events[0].message


def test_parse_macos_unified_wrapped_events() -> None:
    content = '{"events": [{"time": "2024-01-15T10:00:01Z", "level": "info", "message": "ok"}]}'
    events = parse_macos_unified(content, "b1", "c1", "t1")
    assert len(events) == 1
    assert events[0].level == "INFO"


def test_parse_macos_unified_single_object() -> None:
    content = '{"timestamp": "2024-01-15T10:00:03Z", "messageType": "default", "eventMessage": "ping"}'
    events = parse_macos_unified(content, "b1", "c1", "t1")
    assert len(events) == 1


def test_parse_macos_unified_invalid_timestamp_defaults() -> None:
    content = '{"timestamp": "not-a-date", "eventMessage": "x"}'
    events = parse_macos_unified(content, "b1", "c1", "t1")
    assert len(events) == 1


def test_parse_macos_unified_jsonl_fallback() -> None:
    content = 'not-json\n{"timestamp": "2024-01-15T10:00:02Z", "subsystem": "net", "eventMessage": "down"}\n'
    events = parse_macos_unified(content, "b1", "c1", "t1")
    assert len(events) == 1
    assert events[0].component == "net"
