"""Root Cause Agent — hypotheses via Bedrock or template (existing diagnostic strategy)."""

from __future__ import annotations

from portal_shared.agents.base import AgentContext, AgentStepResult, BaseAgent
from portal_shared.agents.tools import AgentToolkit
from portal_shared.models import EvidenceItem

from app.strategies import DiagnosticStrategyFactory


class RootCauseAgent(BaseAgent):
    name = "root_cause"

    async def run(self, ctx: AgentContext) -> AgentStepResult:
        toolkit = AgentToolkit(self._settings)
        raw_templates = await toolkit.fetch_evidence_templates(ctx.error_code)
        templates = [EvidenceItem(**t) for t in raw_templates]

        triage = ctx.notes.get("triage", {})
        similar = []
        if triage.get("playbook_id"):
            similar.append(f"Matched playbook {triage['playbook_id']} for similar signature")

        strategy = DiagnosticStrategyFactory.create(self._settings)
        llm_result = strategy.analyze(
            self._settings,
            ctx.case_id,
            ctx.signature_summary or "unknown",
            templates,
            similar_cases=similar or ["No prior cases"],
        )

        ctx.notes["root_cause"] = llm_result
        return AgentStepResult(
            agent_name=self.name,
            success=True,
            output=llm_result,
            message=f"Generated {len(llm_result.get('hypotheses', []))} hypotheses",
        )
