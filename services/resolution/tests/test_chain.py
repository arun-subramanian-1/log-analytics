from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from portal_shared.events import LogCorrelatedEvent
from portal_shared.models import FailureSignature

from app.chain import DiagnosticEscalationHandler, ResolutionContext


@pytest.mark.asyncio
async def test_diagnostic_escalation_publishes_kafka_event() -> None:
    settings = MagicMock()
    sig = FailureSignature(
        signature_hash="abc123",
        error_code="AUTH_TIMEOUT",
        module="AuthService",
        message_pattern="timeout",
        confidence=0.5,
        event_ids=["e1"],
    )
    event = LogCorrelatedEvent(
        case_id="c1",
        tenant_id="t1",
        batch_id="b1",
        signatures=[sig],
    )
    ctx = ResolutionContext(event=event)

    mock_producer = AsyncMock()
    mock_producer.publish = AsyncMock()
    mock_producer.__aenter__ = AsyncMock(return_value=mock_producer)
    mock_producer.__aexit__ = AsyncMock(return_value=None)

    with patch("app.chain.kafka_producer", return_value=mock_producer):
        handler = DiagnosticEscalationHandler()
        result = await handler.handle(settings, ctx)

    assert result.handled is True
    mock_producer.publish.assert_awaited_once()
