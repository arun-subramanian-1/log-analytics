"""Collection Agent — builds customer manifest and collection request from agent reasoning."""

from __future__ import annotations

import uuid

from portal_shared.agents.base import AgentContext, AgentStepResult, BaseAgent
from portal_shared.models import CollectionManifest, DiagnosticResult, EvidenceItem, Hypothesis


class CollectionAgent(BaseAgent):
    name = "collection"

    async def run(self, ctx: AgentContext) -> AgentStepResult:
        root = ctx.notes.get("root_cause", {})
        hypotheses = [
            Hypothesis(id=h["id"], summary=h["summary"], confidence=h["confidence"])
            for h in root.get("hypotheses", [])
        ]
        evidence_items: list[EvidenceItem] = []
        for item in root.get("missing_evidence", []):
            if isinstance(item, EvidenceItem):
                evidence_items.append(item)
            else:
                evidence_items.append(EvidenceItem(**item))

        request_id = str(uuid.uuid4())
        manifest = CollectionManifest(
            request_id=request_id,
            case_id=ctx.case_id,
            tenant_id=ctx.tenant_id,
            device_id=ctx.device_id,
            items=evidence_items,
            safe_to_auto_collect=root.get("safe_to_auto_collect", True),
            customer_message=root.get(
                "customer_message",
                "Additional diagnostic data is required to resolve this issue.",
            ),
        )
        diagnostic = DiagnosticResult(
            case_id=ctx.case_id,
            hypotheses=hypotheses,
            manifest=manifest,
            model_version="agent-pipeline-v1",
        )
        ctx.notes["diagnostic"] = diagnostic
        ctx.notes["manifest"] = manifest
        return AgentStepResult(
            agent_name=self.name,
            success=True,
            output={
                "request_id": request_id,
                "evidence_count": len(evidence_items),
                "customer_message": manifest.customer_message,
            },
            message="Collection manifest ready",
        )
