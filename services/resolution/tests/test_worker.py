import json
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from portal_shared.events import LogCorrelatedEvent
from portal_shared.models import FailureSignature, NormalizedEvent, Playbook


@pytest.mark.asyncio
async def test_match_playbook_cache_hit() -> None:
    from app.worker import _match_playbook

    pb = Playbook(playbook_id="pb1", title="Fix auth", root_cause="timeout", steps=[])
    cached = json.dumps({"playbook": pb.model_dump(), "confidence": 0.9, "tier": "rule"})
    with patch("app.worker.cache_get", new_callable=AsyncMock, return_value=cached):
        playbook, confidence, tier = await _match_playbook("E1", "M", "hash")
    assert playbook.playbook_id == "pb1"
    assert confidence == 0.9


@pytest.mark.asyncio
async def test_match_playbook_fetches_and_caches() -> None:
    from app.worker import _match_playbook

    mock_resp = MagicMock(status_code=200, text='{"playbook_id": "pb1", "title": "T", "steps": []}')
    mock_resp.json.return_value = {
        "playbook_id": "pb1",
        "title": "T",
        "root_cause": "timeout",
        "steps": [],
    }

    with (
        patch("app.worker.cache_get", new_callable=AsyncMock, return_value=None),
        patch("app.worker.cache_set", new_callable=AsyncMock) as mock_set,
        patch("httpx.AsyncClient") as cls,
    ):
        client = AsyncMock()
        cls.return_value.__aenter__.return_value = client
        client.get.return_value = mock_resp
        playbook, confidence, tier = await _match_playbook("E1", None, None)

    assert playbook is not None
    assert tier == "rule"
    mock_set.assert_awaited_once()


@pytest.mark.asyncio
async def test_handle_correlated_persists_resolution() -> None:
    from app.worker import handle_correlated

    sig = FailureSignature(signature_hash="abc", message_pattern="m", confidence=0.8, event_ids=["e1"])
    event = LogCorrelatedEvent(
        batch_id="b1",
        case_id="c1",
        tenant_id="t1",
        signatures=[sig],
    )
    ctx = MagicMock()
    ctx.playbook = Playbook(playbook_id="pb1", title="T", root_cause="timeout", steps=[])
    ctx.handled = True
    ctx.confidence = 0.9
    ctx.tier = "rule"

    mock_http = AsyncMock()
    with (
        patch("app.worker.build_resolution_chain") as chain_factory,
        patch("httpx.AsyncClient") as cls,
    ):
        chain = AsyncMock()
        chain.handle = AsyncMock(return_value=ctx)
        chain_factory.return_value = chain
        cls.return_value.__aenter__.return_value = mock_http
        await handle_correlated(event.model_dump(mode="json"))

    assert mock_http.post.await_count == 2
