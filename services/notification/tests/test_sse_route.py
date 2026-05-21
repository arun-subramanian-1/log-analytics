from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


async def _fake_stream(*_args, **_kwargs):
    yield "data: {\"type\": \"connected\"}\n\n"


def test_sse_route_uses_event_stream() -> None:
    with patch("app.main.iter_case_sse_events", _fake_stream):
        with TestClient(app) as client:
            with client.stream(
                "GET", "/api/v1/cases/c1/events", params={"tenant_id": "t1"}
            ) as resp:
                assert resp.status_code == 200
                assert resp.headers["content-type"].startswith("text/event-stream")
                chunk = next(resp.iter_lines())
                assert "connected" in chunk
                resp.close()
