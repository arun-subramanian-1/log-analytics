import asyncio
import json

import httpx

from portal_shared.config import get_settings
from portal_shared.events import DiagnosticRequestedEvent, KafkaTopics, LogCorrelatedEvent, ResolutionMatchedEvent
from portal_shared.kafka_client import KafkaConsumerWorker

from app.chain import ResolutionContext, build_resolution_chain
from portal_shared.models import Playbook, ResolutionResult
from portal_shared.observability import setup_observability
from portal_shared.redis_client import cache_get, cache_set

settings = get_settings()
setup_observability(settings)

CONFIDENCE_THRESHOLD = 0.7


async def _fetch_case_error_context(case_id: str, tenant_id: str) -> tuple[str | None, str | None]:
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(
            f"{settings.case_management_url}/api/v1/cases/{case_id}/error-context",
            headers={"X-Tenant-ID": tenant_id},
        )
        if resp.status_code != 200:
            return None, None
        data = resp.json()
        return data.get("error_id"), data.get("product")


async def _ensure_jira_for_case(
    *,
    case_id: str,
    tenant_id: str,
    product: str,
    error_id: str,
    message: str | None = None,
) -> None:
    """POC: create/link Jira when resolution is actionable."""
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            await client.post(
                f"{settings.connector_hub_url}/internal/v1/tickets/ensure",
                json={
                    "case_id": case_id,
                    "product": product,
                    "error_id": error_id,
                    "message": message,
                },
                headers={"X-Tenant-ID": tenant_id},
            )
    except Exception:
        pass


async def _match_playbook(error_code: str | None, module: str | None, signature_hash: str | None) -> tuple[Playbook | None, float, str]:
    cache_key = f"playbook:{error_code}:{module}:{signature_hash}"
    cached = await cache_get(settings, cache_key)
    if cached:
        data = json.loads(cached)
        return Playbook(**data["playbook"]), data["confidence"], data["tier"]

    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{settings.knowledge_base_url}/api/v1/playbooks/match",
            params={"error_code": error_code, "module": module, "signature_hash": signature_hash},
        )
        if resp.status_code == 200 and resp.text and resp.text != "null":
            pb_data = resp.json()
            playbook = Playbook(**pb_data)
            confidence = 0.92 if error_code else 0.75
            tier = "rule"
            await cache_set(settings, cache_key, json.dumps({"playbook": playbook.model_dump(), "confidence": confidence, "tier": tier}))
            return playbook, confidence, tier
    return None, 0.0, "none"


async def handle_correlated(payload: dict) -> None:
    event = LogCorrelatedEvent.model_validate(payload)
    error_id, product = await _fetch_case_error_context(event.case_id, event.tenant_id)
    chain = build_resolution_chain()
    ctx = await chain.handle(
        settings,
        ResolutionContext(event=event, error_id=error_id, product=product),
    )

    if ctx.playbook and ctx.handled and event.signatures:
        sig = event.signatures[0]
        async with httpx.AsyncClient() as client:
            await client.post(
                f"{settings.case_management_url}/api/v1/resolutions",
                params={
                    "case_id": event.case_id,
                    "playbook_id": ctx.playbook.playbook_id,
                    "confidence": ctx.confidence,
                    "tier": ctx.tier,
                    "signature_hash": sig.signature_hash,
                },
                headers={"X-Tenant-ID": event.tenant_id},
            )
            await client.post(
                f"{settings.notification_url}/api/v1/notify",
                json={
                    "tenant_id": event.tenant_id,
                    "case_id": event.case_id,
                    "type": "resolution_matched",
                    "title": ctx.playbook.title,
                },
            )
        if error_id and product and ctx.confidence >= CONFIDENCE_THRESHOLD:
            await _ensure_jira_for_case(
                case_id=event.case_id,
                tenant_id=event.tenant_id,
                product=product,
                error_id=error_id,
                message=ctx.playbook.title,
            )


async def main() -> None:
    worker = KafkaConsumerWorker(
        settings,
        KafkaTopics.LOG_CORRELATED,
        "resolution-worker",
        handle_correlated,
    )
    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())
