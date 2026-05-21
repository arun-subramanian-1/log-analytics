from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from portal_shared.events import LogCorrelatedEvent
from portal_shared.models import FailureSignature, Playbook, PlaybookStep

from app.chain import ResolutionContext, RuleMatchHandler


def _event() -> LogCorrelatedEvent:
    sig = FailureSignature(
        signature_hash="abc",
        error_code="AUTH_TIMEOUT",
        module="AuthService",
        message_pattern="timeout",
        confidence=0.85,
        event_ids=["e1"],
    )
    return LogCorrelatedEvent(
        case_id="c1",
        tenant_id="t1",
        batch_id="b1",
        signatures=[sig],
    )


@pytest.mark.asyncio
async def test_rule_match_handler_publishes_when_confident() -> None:
    settings = MagicMock()
    playbook = Playbook(
        playbook_id="pb1",
        title="Auth",
        root_cause="timeout",
        steps=[PlaybookStep(order=1, title="Fix", description="retry")],
    )
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.text = '{"playbook_id":"pb1"}'
    mock_resp.json.return_value = playbook.model_dump()

    mock_producer = AsyncMock()
    mock_producer.publish = AsyncMock()
    mock_producer.__aenter__ = AsyncMock(return_value=mock_producer)
    mock_producer.__aexit__ = AsyncMock(return_value=None)

    ctx = ResolutionContext(event=_event())
    with (
        patch("app.chain.httpx.AsyncClient") as client_cls,
        patch("app.chain.kafka_producer", return_value=mock_producer),
    ):
        client = AsyncMock()
        client.__aenter__.return_value = client
        client.get.return_value = mock_resp
        client_cls.return_value = client
        handler = RuleMatchHandler()
        result = await handler.handle(settings, ctx)

    assert result.handled is True
    assert result.playbook is not None
    mock_producer.publish.assert_awaited_once()


@pytest.mark.asyncio
async def test_rule_match_skips_without_signatures() -> None:
    event = LogCorrelatedEvent(case_id="c1", tenant_id="t1", batch_id="b1", signatures=[])
    ctx = ResolutionContext(event=event)
    handler = RuleMatchHandler()
    result = await handler.handle(MagicMock(), ctx)
    assert result.handled is False
