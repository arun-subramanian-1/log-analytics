import asyncio

import pytest

from app.observer import CaseEventBroadcaster


@pytest.mark.asyncio
async def test_broadcaster_delivers_to_case_subscriber() -> None:
    broadcaster = CaseEventBroadcaster()
    _key, queue = broadcaster.subscribe("tenant-1", "case-1")
    await broadcaster.publish(
        {"tenant_id": "tenant-1", "case_id": "case-1", "type": "resolution.matched"}
    )
    entry = await asyncio.wait_for(queue.get(), timeout=1.0)
    assert entry["type"] == "resolution.matched"
    assert len(broadcaster.recent("tenant-1")) == 1


@pytest.mark.asyncio
async def test_broadcaster_recent_without_tenant_filter() -> None:
    broadcaster = CaseEventBroadcaster()
    await broadcaster.publish({"tenant_id": "t1", "case_id": "c1", "type": "a"})
    await broadcaster.publish({"tenant_id": "t2", "case_id": "c2", "type": "b"})
    assert len(broadcaster.recent()) == 2
