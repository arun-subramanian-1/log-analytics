from app.parsers.windows_event import parse_windows_event_json


SAMPLE = """{"TimeCreated": "2024-01-15T10:00:05Z", "Level": 2, "ProviderName": "MyApp", "Message": "Failed", "EventID": 1001}
{"timestamp": "2024-01-15T10:00:06Z", "level": "WARN", "provider": "Net", "message": "retry", "event_id": "200"}
"""


def test_parse_windows_event_jsonl() -> None:
    events = parse_windows_event_json(SAMPLE, "b1", "c1", "t1")
    assert len(events) == 2
    assert events[0].level == "ERROR"
    assert events[0].error_code == "1001"
    assert events[1].level == "WARN"
