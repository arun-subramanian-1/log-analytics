from unittest.mock import AsyncMock, patch

import pytest

from portal_shared.agents.base import AgentContext, AgentStepResult
from portal_shared.config import get_settings
from portal_shared.models import CollectionManifest, DiagnosticResult, EvidenceItem, Hypothesis

from app.agents.orchestrator import DiagnosticAgentOrchestrator, context_from_kafka_payload


def test_context_from_kafka_payload_string_signature() -> None:
    ctx = context_from_kafka_payload({"case_id": "c1", "tenant_id": "t1", "signature": "bad"})
    assert ctx.error_code is None


@pytest.mark.asyncio
async def test_apply_side_effects_and_publish() -> None:
    settings = get_settings()
    settings.agents_enabled = True
    orchestrator = DiagnosticAgentOrchestrator(settings)
    ctx = AgentContext(case_id="c1", tenant_id="t1", device_id="d1")
    diagnostic = DiagnosticResult(
        case_id="c1",
        hypotheses=[Hypothesis(id="h1", summary="s", confidence=0.5)],
        manifest=CollectionManifest(
            request_id="r1",
            case_id="c1",
            tenant_id="t1",
            device_id="d1",
            items=[],
            customer_message="msg",
        ),
    )
    from app.agents.orchestrator import WorkflowResult

    result = WorkflowResult(context=ctx, trace=[], diagnostic=diagnostic)

    mock_http = AsyncMock()
    with patch("httpx.AsyncClient") as cls:
        cls.return_value.__aenter__.return_value = mock_http
        await orchestrator.apply_side_effects(result)
    assert mock_http.post.await_count == 2
    assert mock_http.patch.await_count == 1

    mock_producer = AsyncMock()
    mock_cm = AsyncMock()
    mock_cm.__aenter__.return_value = mock_producer
    with patch("app.agents.orchestrator.kafka_producer", return_value=mock_cm):
        await orchestrator.publish_completed(result)
    mock_producer.publish.assert_awaited_once()


@pytest.mark.asyncio
async def test_publish_skipped_when_agents_disabled() -> None:
    settings = get_settings()
    settings.agents_enabled = False
    orchestrator = DiagnosticAgentOrchestrator(settings)
    from app.agents.orchestrator import WorkflowResult

    result = WorkflowResult(context=AgentContext(case_id="c1", tenant_id="t1"), trace=[])
    with patch("app.agents.orchestrator.kafka_producer") as mock_factory:
        await orchestrator.publish_completed(result)
        mock_factory.assert_not_called()


@pytest.mark.asyncio
async def test_run_stops_on_failure() -> None:
    settings = get_settings()
    orchestrator = DiagnosticAgentOrchestrator(settings)
    ctx = AgentContext(case_id="c1", tenant_id="t1")

    with patch("app.agents.triage_agent.TriageAgent.run", new_callable=AsyncMock) as triage:
        triage.return_value = AgentStepResult(agent_name="triage", success=False)
        result = await orchestrator.run(ctx)
    assert len(result.trace) == 1
