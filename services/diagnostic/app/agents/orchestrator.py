"""Multi-agent orchestrator — runs triage → root cause → collection pipeline."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Optional

import httpx

from portal_shared.agents.base import AgentContext, AgentStepResult
from portal_shared.config import Settings
from portal_shared.events import AgentWorkflowCompletedEvent, KafkaTopics
from portal_shared.factories import kafka_producer
from portal_shared.models import DiagnosticResult

from app.agents.collection_agent import CollectionAgent
from app.agents.root_cause_agent import RootCauseAgent
from app.agents.triage_agent import TriageAgent


@dataclass
class WorkflowResult:
    context: AgentContext
    trace: list[AgentStepResult] = field(default_factory=list)
    diagnostic: DiagnosticResult | None = None


class DiagnosticAgentOrchestrator:
    """
    Coordinates specialized agents (supervisor pattern).
    Replaces monolithic diagnostic handler when agents_enabled.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._pipeline: list[type] = [TriageAgent, RootCauseAgent, CollectionAgent]

    async def run(self, ctx: AgentContext) -> WorkflowResult:
        trace: list[AgentStepResult] = []
        for agent_cls in self._pipeline:
            agent = agent_cls(self._settings)
            step = await agent.run(ctx)
            trace.append(step)
            if not step.success:
                break

        diagnostic = ctx.notes.get("diagnostic")
        return WorkflowResult(context=ctx, trace=trace, diagnostic=diagnostic)

    async def apply_side_effects(self, result: WorkflowResult) -> None:
        """Persist collection request, update case, notify UI."""
        if not result.diagnostic:
            return
        manifest = result.diagnostic.manifest
        ctx = result.context
        coll_body: dict[str, Any] = {
            "case_id": ctx.case_id,
            "manifest": manifest.model_dump(mode="json"),
        }
        if ctx.device_id:
            coll_body["device_id"] = ctx.device_id
        async with httpx.AsyncClient() as client:
            await client.post(
                f"{self._settings.case_management_url}/api/v1/collection-requests",
                json=coll_body,
                headers={"X-Tenant-ID": ctx.tenant_id},
            )
            await client.patch(
                f"{self._settings.case_management_url}/api/v1/cases/{ctx.case_id}/status",
                params={"status": "needs_collection"},
                headers={"X-Tenant-ID": ctx.tenant_id},
            )
            await client.post(
                f"{self._settings.notification_url}/api/v1/notify",
                json={
                    "tenant_id": ctx.tenant_id,
                    "case_id": ctx.case_id,
                    "type": "agent_workflow_completed",
                    "title": "AI agents completed diagnostic",
                    "message": manifest.customer_message,
                },
            )

    async def publish_completed(self, result: WorkflowResult) -> None:
        if not self._settings.agents_enabled:
            return
        event = AgentWorkflowCompletedEvent(
            case_id=result.context.case_id,
            tenant_id=result.context.tenant_id,
            agent_trace=[asdict(s) for s in result.trace],
            diagnostic=result.diagnostic,
        )
        async with kafka_producer(self._settings) as producer:
            await producer.publish(
                KafkaTopics.AGENT_WORKFLOW_COMPLETED,
                event,
                key=result.context.tenant_id,
            )


def _normalize_device_id(raw: Any) -> Optional[str]:
    if raw in (None, "", "unknown-device"):
        return None
    return str(raw)


def context_from_kafka_payload(payload: dict[str, Any]) -> AgentContext:
    signature = payload.get("signature") or {}
    if not isinstance(signature, dict):
        signature = {}
    error_code = signature.get("error_code")
    module = signature.get("module")
    return AgentContext(
        case_id=payload["case_id"],
        tenant_id=payload["tenant_id"],
        device_id=_normalize_device_id(payload.get("device_id")),
        error_code=error_code,
        module=module,
        signature_summary=(
            f"{error_code}:{module}:{signature.get('message_pattern', 'unknown')}"
        ),
        signature_hash=signature.get("signature_hash"),
    )
