import asyncio
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.main import app, iter_case_sse_events
from app.observer import CaseEventBroadcaster


def test_health() -> None:
    with TestClient(app) as client:
        resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["service"] == "notification"


@pytest.mark.asyncio
async def test_sse_stream_delivers_published_event() -> None:
    broadcaster = CaseEventBroadcaster()
    key, queue = broadcaster.subscribe("t1", "c1")
    disconnected = False

    async def is_disconnected() -> bool:
        return disconnected

    stream = iter_case_sse_events("c1", key, queue, broadcaster, is_disconnected)
    connected = await stream.__anext__()
    assert "connected" in connected

    await broadcaster.publish(
        {"tenant_id": "t1", "case_id": "c1", "type": "test", "title": "T"}
    )
    event_line = await asyncio.wait_for(stream.__anext__(), timeout=1.0)
    assert "test" in event_line
    disconnected = True
    await stream.aclose()


@pytest.mark.asyncio
async def test_sse_keepalive_until_disconnect() -> None:
    broadcaster = CaseEventBroadcaster()
    key, queue = broadcaster.subscribe("t1", "c2")
    disconnected = False

    async def is_disconnected() -> bool:
        return disconnected

    stream = iter_case_sse_events("c2", key, queue, broadcaster, is_disconnected)

    await stream.__anext__()
    with patch("app.main.asyncio.wait_for", side_effect=asyncio.TimeoutError):
        line = await stream.__anext__()
    assert line.startswith(": keepalive")
    disconnected = True
    await stream.aclose()
