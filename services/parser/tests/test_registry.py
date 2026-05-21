from portal_shared.models import LogType

from app.parsers.registry import ParserRegistry, default_registry


SAMPLE = "2024-01-15T10:00:05Z ERROR module=AuthService error_code=AUTH_TIMEOUT timeout\n"


def test_default_registry_parses_raw_text() -> None:
    reg = default_registry()
    events = reg.parse(LogType.RAW_TEXT, SAMPLE, "b1", "c1", "t1")
    assert len(events) >= 1
    assert events[0].error_code == "AUTH_TIMEOUT"


def test_registry_returns_empty_for_unknown_type() -> None:
    reg = ParserRegistry()
    assert reg.parse("unknown", SAMPLE, "b1", "c1", "t1") == []


def test_default_registry_macos_and_windows() -> None:
    reg = default_registry()
    macos = reg.parse(
        LogType.MACOS_UNIFIED,
        '{"timestamp": "2024-01-15T10:00:00Z", "eventMessage": "ok"}',
        "b1",
        "c1",
        "t1",
    )
    assert len(macos) == 1
    win = reg.parse(
        LogType.WINDOWS_EVENT,
        '{"timestamp": "2024-01-15T10:00:00Z", "level": "ERROR", "message": "fail"}',
        "b1",
        "c1",
        "t1",
    )
    assert len(win) == 1
