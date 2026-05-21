"""Triage Agent — classifies failure urgency and routing (rules vs deep diagnostic)."""

from __future__ import annotations

import httpx

from portal_shared.agents.base import AgentContext, AgentStepResult, BaseAgent
from portal_shared.agents.tools import AgentToolkit


class TriageAgent(BaseAgent):
    name = "triage"

    async def run(self, ctx: AgentContext) -> AgentStepResult:
        toolkit = AgentToolkit(self._settings)
        playbook = None
        try:
            playbook = await toolkit.match_playbook(
                error_code=ctx.error_code,
                module=ctx.module,
                signature_hash=ctx.signature_hash,
            )
        except httpx.HTTPError:
            playbook = None

        if playbook:
            priority = "low"
            route = "known_issue_candidate"
            urgency = "normal"
        elif ctx.error_code and ctx.error_code.startswith("AUTH"):
            priority = "high"
            route = "identity_investigation"
            urgency = "high"
        elif ctx.error_code and "DB" in (ctx.error_code or ""):
            priority = "critical"
            route = "data_plane_investigation"
            urgency = "critical"
        else:
            priority = "medium"
            route = "unknown_deep_diagnostic"
            urgency = "medium"

        output = {
            "priority": priority,
            "urgency": urgency,
            "route": route,
            "playbook_match": playbook is not None,
            "playbook_id": playbook.get("playbook_id") if playbook else None,
        }
        ctx.notes["triage"] = output
        return AgentStepResult(
            agent_name=self.name,
            success=True,
            output=output,
            message=f"Routed to {route} ({urgency})",
        )
