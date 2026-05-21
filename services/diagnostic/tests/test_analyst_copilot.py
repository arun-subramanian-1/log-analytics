from unittest.mock import AsyncMock, patch

import pytest

from portal_shared.agents.base import AgentContext
from portal_shared.config import get_settings
from portal_shared.models import CollectionManifest, DiagnosticResult, EvidenceItem, EvidenceType, Hypothesis

from app.agents.analyst_copilot_agent import AnalystCopilotAgent


@pytest.mark.asyncio
async def test_copilot_playbook_answer() -> None:
    settings = get_settings()
    ctx = AgentContext(case_id="c1", tenant_id="t1", error_code="E1")
    with patch("app.agents.analyst_copilot_agent.AgentToolkit") as toolkit_cls:
        toolkit = toolkit_cls.return_value
        toolkit.fetch_playbooks = AsyncMock(return_value=[])
        toolkit.match_playbook = AsyncMock(
            return_value={
                "title": "Fix auth",
                "root_cause": "timeout",
                "steps": [{"description": "retry login"}],
            }
        )
        result = await AnalystCopilotAgent(settings, question="What is the fix?").run(ctx)
    assert "Fix auth" in result.output["answer"]


@pytest.mark.asyncio
async def test_copilot_collection_and_default_paths() -> None:
    settings = get_settings()
    ctx = AgentContext(case_id="c1", tenant_id="t1", error_code="E1", signature_summary="sig")
    ctx.notes["triage"] = {"route": "identity", "urgency": "high"}
    manifest = CollectionManifest(
        request_id="r1",
        case_id="c1",
        tenant_id="t1",
        device_id="d1",
        items=[
            EvidenceItem(
                type=EvidenceType.LOG,
                channel="App",
                provider="Auth",
                hours=1,
                reason="need logs",
            )
        ],
        customer_message="collect",
    )
    ctx.notes["diagnostic"] = DiagnosticResult(
        case_id="c1",
        hypotheses=[Hypothesis(id="h1", summary="s", confidence=0.5)],
        manifest=manifest,
    )

    with patch("app.agents.analyst_copilot_agent.AgentToolkit") as toolkit_cls:
        toolkit = toolkit_cls.return_value
        toolkit.fetch_playbooks = AsyncMock(return_value=[{"id": "pb1"}])
        toolkit.match_playbook = AsyncMock(return_value=None)
        toolkit.fetch_evidence_templates = AsyncMock(return_value=[{"id": "t1"}])

        collect = await AnalystCopilotAgent(settings, question="What evidence to collect?").run(ctx)
        assert "Collection needs" in collect.output["answer"]

        ctx.notes.pop("diagnostic")
        templates = await AnalystCopilotAgent(settings, question="missing evidence?").run(ctx)
        assert "evidence template" in templates.output["answer"].lower()

        default = await AnalystCopilotAgent(settings, question="status?").run(ctx)
        assert "identity" in default.output["answer"]
