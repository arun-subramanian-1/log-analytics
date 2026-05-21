from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from portal_shared.agents.base import AgentContext
from portal_shared.agents.tools import AgentToolkit
from portal_shared.config import get_settings
from portal_shared.models import EvidenceItem, EvidenceType

from app.agents.collection_agent import CollectionAgent
from app.agents.root_cause_agent import RootCauseAgent
from app.agents.triage_agent import TriageAgent


@pytest.mark.asyncio
async def test_triage_with_playbook_match() -> None:
    settings = get_settings()
    ctx = AgentContext(case_id="c1", tenant_id="t1", error_code="UNKNOWN", module="X")
    agent = TriageAgent(settings)

    with patch.object(AgentToolkit, "match_playbook", new_callable=AsyncMock) as mock_match:
        mock_match.return_value = {"playbook_id": "pb-1"}
        result = await agent.run(ctx)
    assert result.output["route"] == "known_issue_candidate"
    assert result.output["playbook_id"] == "pb-1"


@pytest.mark.asyncio
async def test_triage_db_route() -> None:
    settings = get_settings()
    ctx = AgentContext(case_id="c1", tenant_id="t1", error_code="DB_CONN.REFUSED", module="DB")
    result = await TriageAgent(settings).run(ctx)
    assert result.output["route"] == "data_plane_investigation"
    assert result.output["urgency"] == "critical"


@pytest.mark.asyncio
async def test_triage_http_error_falls_back() -> None:
    settings = get_settings()
    ctx = AgentContext(case_id="c1", tenant_id="t1", error_code="OTHER", module="M")
    with patch.object(AgentToolkit, "match_playbook", new_callable=AsyncMock) as mock_match:
        mock_match.side_effect = httpx.HTTPError("down")
        result = await TriageAgent(settings).run(ctx)
    assert result.output["route"] == "unknown_deep_diagnostic"


@pytest.mark.asyncio
async def test_root_cause_agent_builds_notes() -> None:
    settings = get_settings()
    ctx = AgentContext(case_id="c1", tenant_id="t1", error_code="AUTH_TIMEOUT", signature_summary="sig")
    ctx.notes["triage"] = {"playbook_id": "pb-1"}
    templates = [
        EvidenceItem(
            type=EvidenceType.LOG,
            channel="Application",
            provider="Auth",
            hours=1,
            reason="logs",
        )
    ]
    llm_out = {
        "hypotheses": [{"id": "h1", "summary": "s", "confidence": 0.6}],
        "missing_evidence": [templates[0].model_dump()],
        "safe_to_auto_collect": True,
        "customer_message": "collect",
    }

    with (
        patch.object(AgentToolkit, "fetch_evidence_templates", new_callable=AsyncMock, return_value=[templates[0].model_dump()]),
        patch("app.agents.root_cause_agent.DiagnosticStrategyFactory.create") as factory,
    ):
        strategy = MagicMock()
        strategy.analyze.return_value = llm_out
        factory.return_value = strategy
        result = await RootCauseAgent(settings).run(ctx)

    assert result.success
    assert ctx.notes["root_cause"]["hypotheses"]


@pytest.mark.asyncio
async def test_collection_agent_builds_diagnostic() -> None:
    settings = get_settings()
    ctx = AgentContext(case_id="c1", tenant_id="t1", device_id="dev-1")
    evidence = EvidenceItem(
        type=EvidenceType.LOG,
        channel="Application",
        provider="Auth",
        hours=1,
        reason="logs",
    )
    ctx.notes["root_cause"] = {
        "hypotheses": [{"id": "h1", "summary": "s", "confidence": 0.5}],
        "missing_evidence": [evidence.model_dump()],
        "safe_to_auto_collect": False,
        "customer_message": "need logs",
    }
    result = await CollectionAgent(settings).run(ctx)
    assert result.success
    assert ctx.notes["diagnostic"].manifest.customer_message == "need logs"
