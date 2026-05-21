"""Chain of Responsibility: rule match → diagnostic escalation."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

import httpx

from portal_shared.config import Settings
from portal_shared.events import DiagnosticRequestedEvent, KafkaTopics, LogCorrelatedEvent, ResolutionMatchedEvent
from portal_shared.factories import kafka_producer
from portal_shared.models import Playbook, ResolutionResult

CONFIDENCE_THRESHOLD = 0.7


@dataclass
class ResolutionContext:
    event: LogCorrelatedEvent
    error_id: str | None = None
    product: str | None = None
    playbook: Playbook | None = None
    confidence: float = 0.0
    tier: str = "none"
    handled: bool = False


class ResolutionHandler(ABC):
    def __init__(self, nxt: ResolutionHandler | None = None) -> None:
        self._next = nxt

    async def handle(self, settings: Settings, ctx: ResolutionContext) -> ResolutionContext:
        if await self._try_handle(settings, ctx):
            return ctx
        if self._next:
            return await self._next.handle(settings, ctx)
        return ctx

    @abstractmethod
    async def _try_handle(self, settings: Settings, ctx: ResolutionContext) -> bool: ...


class RuleMatchHandler(ResolutionHandler):
    """First link: knowledge-base rule / signature match."""

    async def _try_handle(self, settings: Settings, ctx: ResolutionContext) -> bool:
        if not ctx.event.signatures:
            return False
        sig = ctx.event.signatures[0]
        async with httpx.AsyncClient() as client:
            params: dict[str, str] = {
                "error_code": sig.error_code or "",
                "module": sig.module or "",
                "signature_hash": sig.signature_hash or "",
            }
            if ctx.error_id:
                params["error_id"] = ctx.error_id
            resp = await client.get(
                f"{settings.knowledge_base_url}/api/v1/playbooks/match",
                params={k: v for k, v in params.items() if v},
            )
            if resp.status_code == 200 and resp.text and resp.text != "null":
                ctx.playbook = Playbook(**resp.json())
                ctx.confidence = 0.92 if sig.error_code else 0.75
                ctx.tier = "rule"
                if ctx.confidence >= CONFIDENCE_THRESHOLD:
                    ctx.handled = True
                    await self._publish_resolution(settings, ctx, sig.signature_hash)
                return ctx.handled
        return False

    async def _publish_resolution(
        self, settings: Settings, ctx: ResolutionContext, signature_hash: str | None
    ) -> None:
        resolution = ResolutionResult(
            case_id=ctx.event.case_id,
            playbook=ctx.playbook,
            confidence=ctx.confidence,
            tier=ctx.tier,
            signature_hash=signature_hash,
        )
        async with kafka_producer(settings) as producer:
            await producer.publish(
                KafkaTopics.RESOLUTION_MATCHED,
                ResolutionMatchedEvent(
                    case_id=ctx.event.case_id,
                    tenant_id=ctx.event.tenant_id,
                    resolution=resolution,
                ),
                key=ctx.event.tenant_id,
            )


class DiagnosticEscalationHandler(ResolutionHandler):
    """Fallback link: request AI / template diagnostic."""

    async def _try_handle(self, settings: Settings, ctx: ResolutionContext) -> bool:
        async with kafka_producer(settings) as producer:
            diag_payload: dict = {"reason": "no_match_or_low_confidence"}
            if ctx.event.signatures:
                diag_payload["signature"] = ctx.event.signatures[0].model_dump()
            await producer.publish(
                KafkaTopics.DIAGNOSTIC_REQUESTED,
                DiagnosticRequestedEvent(
                    case_id=ctx.event.case_id,
                    tenant_id=ctx.event.tenant_id,
                    diagnostic=diag_payload,
                ),
                key=ctx.event.tenant_id,
            )
        ctx.handled = True
        return True


def build_resolution_chain() -> ResolutionHandler:
    return RuleMatchHandler(DiagnosticEscalationHandler())
