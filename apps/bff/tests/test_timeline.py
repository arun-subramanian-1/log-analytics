from unittest.mock import MagicMock, patch

from app.timeline import _build_correlation_summary, query_case_timeline
from portal_shared.config import Settings


def test_build_correlation_summary_groups_events() -> None:
    events = [
        {"error_code": "AUTH_TIMEOUT", "module": "Auth", "message": "timeout a"},
        {"error_code": "AUTH_TIMEOUT", "module": "Auth", "message": "timeout b"},
        {"message": "info line"},
    ]
    summary = _build_correlation_summary(events)
    assert len(summary) == 2
    auth = next(s for s in summary if s.get("error_code") == "AUTH_TIMEOUT")
    assert auth["event_count"] == 2


def test_query_case_timeline_missing_index() -> None:
    settings = Settings(opensearch_url="http://localhost:9200")
    mock_client = MagicMock()
    mock_client.indices.exists.return_value = False
    with patch("app.timeline._client", return_value=mock_client):
        result = query_case_timeline(settings, tenant_id="t1", case_id="c1")
    assert result["events"] == []
    assert result["correlation_summary"] == []
