from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from portal_shared.events import LogCorrelatedEvent
from portal_shared.models import FailureSignature, Playbook, PlaybookStep

from app.chain import ResolutionContext, RuleMatchHandler, build_resolution_chain


@pytest.mark.asyncio
async def test_rule_match_handler_no_signatures() -> None:
    ctx = ResolutionContext(event=LogCorrelatedEvent(batch_id="b", case_id="c", tenant_id="t", signatures=[]))
    handler = RuleMatchHandler()
    assert await handler._try_handle(MagicMock(), ctx) is False


@pytest.mark.asyncio
async def test_rule_match_handler_success() -> None:
    sig = FailureSignature(
        signature_hash="h1",
        error_code="E1",
        module="M",
        message_pattern="m",
        confidence=0.5,
        event_ids=["e1"],
    )
    ctx = ResolutionContext(
        event=LogCorrelatedEvent(batch_id="b", case_id="c", tenant_id="t", signatures=[sig])
    )
    mock_resp = MagicMock(status_code=200, text='{"playbook_id": "pb", "title": "T", "steps": []}')
    mock_resp.json.return_value = {
        "playbook_id": "pb",
        "title": "T",
        "root_cause": "timeout",
        "steps": [],
    }

    mock_producer = AsyncMock()
    mock_cm = AsyncMock()
    mock_cm.__aenter__.return_value = mock_producer

    with patch("httpx.AsyncClient") as cls, patch("app.chain.kafka_producer", return_value=mock_cm):
        client = AsyncMock()
        cls.return_value.__aenter__.return_value = client
        client.get.return_value = mock_resp
        handler = RuleMatchHandler()
        assert await handler._try_handle(MagicMock(), ctx) is True
        assert ctx.playbook.playbook_id == "pb"


@pytest.mark.asyncio
async def test_build_resolution_chain_delegates_to_escalation() -> None:
    sig = FailureSignature(
        signature_hash="h1",
        error_code=None,
        module=None,
        message_pattern="m",
        confidence=0.5,
        event_ids=["e1"],
    )
    ctx = ResolutionContext(
        event=LogCorrelatedEvent(batch_id="b", case_id="c", tenant_id="t", signatures=[sig])
    )
    mock_resp = MagicMock(status_code=404, text="")

    mock_producer = AsyncMock()
    mock_cm = AsyncMock()
    mock_cm.__aenter__.return_value = mock_producer

    with patch("httpx.AsyncClient") as cls, patch("app.chain.kafka_producer", return_value=mock_cm):
        client = AsyncMock()
        cls.return_value.__aenter__.return_value = client
        client.get.return_value = mock_resp
        result = await build_resolution_chain().handle(MagicMock(), ctx)
    assert result.handled is True
