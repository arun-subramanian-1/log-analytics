import asyncio
import hashlib

import httpx
from opensearchpy import OpenSearch

from portal_shared.config import get_settings
from portal_shared.events import (
    FailureSignatureDetectedEvent,
    KafkaTopics,
    LogBatchParsedEvent,
    LogCorrelatedEvent,
)
from portal_shared.kafka_client import KafkaConsumerWorker, KafkaProducerClient
from portal_shared.models import FailureSignature, NormalizedEvent
from portal_shared.observability import setup_observability

settings = get_settings()
setup_observability(settings)


def _get_opensearch() -> OpenSearch:
    return OpenSearch(
        hosts=[settings.opensearch_url],
        use_ssl=settings.opensearch_url.startswith("https"),
        verify_certs=False,
    )


def _index_name(tenant_id: str) -> str:
    return f"{settings.opensearch_index_prefix}-{tenant_id}"


def _ensure_index(client: OpenSearch, index: str) -> None:
    if not client.indices.exists(index=index):
        client.indices.create(
            index=index,
            body={
                "mappings": {
                    "properties": {
                        "timestamp": {"type": "date"},
                        "level": {"type": "keyword"},
                        "message": {"type": "text"},
                        "error_code": {"type": "keyword"},
                        "module": {"type": "keyword"},
                        "case_id": {"type": "keyword"},
                    }
                }
            },
        )


def _build_signature(events: list[NormalizedEvent]) -> FailureSignature | None:
    errors = [e for e in events if e.level in ("ERROR", "FATAL")]
    if not errors:
        return None
    primary = errors[0]
    sig_input = f"{primary.error_code or ''}:{primary.module or ''}:{primary.message[:200]}"
    sig_hash = hashlib.sha256(sig_input.encode()).hexdigest()[:16]
    return FailureSignature(
        signature_hash=sig_hash,
        error_code=primary.error_code,
        module=primary.module,
        message_pattern=primary.message[:200],
        confidence=0.85 if primary.error_code else 0.6,
        event_ids=[e.event_id for e in errors[:10]],
    )


async def _enrich_source_map(event: NormalizedEvent) -> NormalizedEvent:
    if event.source_file:
        return event
    async with httpx.AsyncClient() as client:
        try:
            resp = await client.get(
                f"{settings.knowledge_base_url}/api/v1/source-maps/resolve",
                params={"error_code": event.error_code, "module": event.module},
                timeout=5.0,
            )
            if resp.status_code == 200:
                data = resp.json()
                event.source_file = data.get("source_file")
                event.source_line = data.get("source_line")
        except httpx.HTTPError:
            pass
    return event


async def handle_parsed(payload: dict) -> None:
    event = LogBatchParsedEvent.model_validate(payload)
    client = _get_opensearch()
    index = _index_name(event.tenant_id)
    _ensure_index(client, index)

    enriched = []
    for e in event.events:
        enriched.append(await _enrich_source_map(e))
        doc = e.model_dump(mode="json")
        client.index(index=index, id=e.event_id, body=doc)

    signature = _build_signature(enriched)
    signatures = [signature] if signature else []

    correlated = LogCorrelatedEvent(
        batch_id=event.batch_id,
        case_id=event.case_id,
        tenant_id=event.tenant_id,
        signatures=signatures,
    )

    producer = KafkaProducerClient(settings)
    await producer.start()
    try:
        await producer.publish(
            KafkaTopics.LOG_CORRELATED,
            correlated,
            key=event.tenant_id,
        )
        if signature:
            await producer.publish(
                KafkaTopics.FAILURE_SIGNATURE_DETECTED,
                FailureSignatureDetectedEvent(
                    case_id=event.case_id,
                    tenant_id=event.tenant_id,
                    signature=signature,
                ),
                key=event.tenant_id,
            )
    finally:
        await producer.stop()

    async with httpx.AsyncClient() as http:
        await http.patch(
            f"{settings.case_management_url}/api/v1/cases/{event.case_id}/status",
            params={"status": "analyzing"},
            headers={"X-Tenant-ID": event.tenant_id},
        )


async def main() -> None:
    worker = KafkaConsumerWorker(
        settings,
        KafkaTopics.LOG_BATCH_PARSED,
        "correlation-worker",
        handle_parsed,
    )
    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())
