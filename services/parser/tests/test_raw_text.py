from app.parsers.raw_text import parse_raw_text

SAMPLE_LOG = """2024-01-15T10:00:01Z INFO module=AuthService User login successful
2024-01-15T10:00:05Z ERROR module=AuthService error_code=AUTH_TIMEOUT Connection timed out
  at com.example.auth.TokenValidator.validate(TokenValidator.java:142)
  at com.example.auth.AuthService.login(AuthService.java:88)
2024-01-15T10:00:06Z WARN module=Network Retry attempt 1
"""


def test_parse_raw_text_extracts_events():
    events = parse_raw_text(SAMPLE_LOG, "batch-1", "case-1", "tenant-1")
    assert len(events) >= 2
    errors = [e for e in events if e.level == "ERROR"]
    assert len(errors) == 1
    assert errors[0].error_code == "AUTH_TIMEOUT"
    assert errors[0].module == "AuthService"
    assert errors[0].source_file == "TokenValidator.java"
    assert errors[0].source_line == 142


def test_parse_raw_text_detects_levels():
    events = parse_raw_text(SAMPLE_LOG, "batch-1", "case-1", "tenant-1")
    levels = {e.level for e in events}
    assert "INFO" in levels
    assert "ERROR" in levels
