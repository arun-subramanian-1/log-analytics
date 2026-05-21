import pytest
from fastapi.testclient import TestClient

from app.main import app, iter_case_sse_events
from app.observer import CaseEventBroadcaster


def test_notify_and_list() -> None:
    with TestClient(app) as client:
        resp = client.post(
            "/api/v1/notify",
            json={
                "tenant_id": "t1",
                "case_id": "c1",
                "type": "resolution.matched",
                "title": "Playbook matched",
                "message": "Auth timeout",
            },
        )
        assert resp.status_code == 200
        listed = client.get("/api/v1/notifications", params={"tenant_id": "t1"})
        assert listed.status_code == 200
        assert len(listed.json()) >= 1


@pytest.mark.asyncio
async def test_sse_connected_event() -> None:
    broadcaster = CaseEventBroadcaster()
    key, queue = broadcaster.subscribe("t1", "c1")
    disconnected = False

    async def is_disconnected() -> bool:
        return disconnected

    stream = iter_case_sse_events("c1", key, queue, broadcaster, is_disconnected)
    first = await stream.__anext__()
    assert "connected" in first
    assert '"case_id": "c1"' in first
    disconnected = True
    await stream.aclose()
