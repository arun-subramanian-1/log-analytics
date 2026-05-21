import asyncio
from urllib.parse import urlparse

from portal_shared.config import get_settings
from portal_shared.events import KafkaTopics, LogBatchParsedEvent, LogBatchReceivedEvent
from portal_shared.factories import kafka_producer
from portal_shared.kafka_client import KafkaConsumerWorker
from portal_shared.observability import setup_observability
from portal_shared.s3_client import download_bytes

from app.parsers.registry import default_registry

PARSER_REGISTRY = default_registry()

settings = get_settings()
setup_observability(settings)


def _parse_s3_uri(s3_uri: str) -> tuple[str, str]:
    parsed = urlparse(s3_uri)
    return parsed.netloc, parsed.path.lstrip("/")


async def handle_batch_received(payload: dict) -> None:
    event = LogBatchReceivedEvent.model_validate(payload)
    batch = event.batch
    bucket, key = _parse_s3_uri(batch.s3_uri)
    raw = download_bytes(settings, bucket, key)
    content = raw.decode("utf-8", errors="replace")

    all_events = []
    for log_type in batch.log_types:
        all_events.extend(
            PARSER_REGISTRY.parse(
                log_type, content, batch.batch_id, batch.case_id, batch.tenant_id
            )
        )

    parsed_event = LogBatchParsedEvent(
        batch_id=batch.batch_id,
        case_id=batch.case_id,
        tenant_id=batch.tenant_id,
        events=all_events,
        event_count=len(all_events),
    )

    async with kafka_producer(settings) as producer:
        await producer.publish(
            KafkaTopics.LOG_BATCH_PARSED,
            parsed_event,
            key=f"{batch.tenant_id}:{batch.case_id}",
        )


async def main() -> None:
    worker = KafkaConsumerWorker(
        settings,
        KafkaTopics.LOG_BATCH_RECEIVED,
        "parser-worker",
        handle_batch_received,
    )
    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())
