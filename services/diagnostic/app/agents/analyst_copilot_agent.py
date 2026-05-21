"""Analyst Copilot Agent — answers support questions using tools (playbook + triage context)."""

from __future__ import annotations

from portal_shared.agents.base import AgentContext, AgentStepResult, BaseAgent
from portal_shared.agents.tools import AgentToolkit


class AnalystCopilotAgent(BaseAgent):
    name = "analyst_copilot"

    def __init__(self, settings, *, question: str) -> None:
        super().__init__(settings)
        self._question = question

    async def run(self, ctx: AgentContext) -> AgentStepResult:
        toolkit = AgentToolkit(self._settings)
        playbooks = await toolkit.fetch_playbooks()
        playbook = await toolkit.match_playbook(
            error_code=ctx.error_code,
            module=ctx.module,
            signature_hash=ctx.signature_hash,
        )

        q = self._question.lower()
        if "playbook" in q or "fix" in q or "resolve" in q:
            if playbook:
                answer = (
                    f"Known issue: {playbook['title']}. Root cause: {playbook['root_cause']}. "
                    f"First step: {playbook['steps'][0]['description']}"
                )
            else:
                answer = (
                    "No matching playbook yet. Run diagnostic workflow or wait for "
                    "agent pipeline to propose collection items."
                )
        elif "collect" in q or "evidence" in q or "missing" in q:
            diag = ctx.notes.get("diagnostic")
            if diag and hasattr(diag, "manifest"):
                items = diag.manifest.items
                answer = f"Collection needs {len(items)} item(s): " + "; ".join(
                    i.reason for i in items[:3]
                )
            else:
                templates = await toolkit.fetch_evidence_templates(ctx.error_code)
                answer = f"Suggested {len(templates)} evidence template(s) for {ctx.error_code or 'this signature'}."
        else:
            triage = ctx.notes.get("triage", {})
            answer = (
                f"Case {ctx.case_id}: signature={ctx.signature_summary}. "
                f"Triage route={triage.get('route', 'pending')}, urgency={triage.get('urgency', 'unknown')}. "
                f"Matched playbooks in KB: {len(playbooks)}."
            )

        return AgentStepResult(
            agent_name=self.name,
            success=True,
            output={"answer": answer, "question": self._question},
            message="Copilot response ready",
        )
