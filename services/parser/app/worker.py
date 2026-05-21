import asyncio
import logging
from urllib.parse import urlparse

from portal_shared.config import get_settings
from portal_shared.events import KafkaTopics, LogBatchParsedEvent, LogBatchReceivedEvent
from portal_shared.factories import kafka_producer
from portal_shared.kafka_client import KafkaConsumerWorker
from portal_shared.observability import setup_observability
from portal_shared.s3_client import download_bytes

from app.parsers.registry import default_registry

logger = logging.getLogger(__name__)

PARSER_REGISTRY = default_registry()

settings = get_settings()
setup_observability(settings)


def _parse_s3_uri(s3_uri: str) -> tuple[str, str]:
    parsed = urlparse(s3_uri)
    return parsed.netloc, parsed.path.lstrip("/")


async def handle_batch_received(payload: dict) -> None:
    event = LogBatchReceivedEvent.model_validate(payload)
    batch = event.batch
    logger.info(
        "log.batch.received: batch_id=%s case_id=%s tenant_id=%s s3_uri=%s log_types=%s",
        batch.batch_id,
        batch.case_id,
        batch.tenant_id,
        batch.s3_uri,
        batch.log_types,
    )
    try:
        bucket, key = _parse_s3_uri(batch.s3_uri)
        raw = download_bytes(settings, bucket, key)
        content = raw.decode("utf-8", errors="replace")
        logger.info(
            "s3 download ok: batch_id=%s bucket=%s key=%s bytes=%d",
            batch.batch_id,
            bucket,
            key,
            len(raw),
        )

        all_events = []
        for log_type in batch.log_types:
            parsed = PARSER_REGISTRY.parse(
                log_type, content, batch.batch_id, batch.case_id, batch.tenant_id
            )
            logger.info(
                "parsed log_type=%s batch_id=%s events=%d",
                log_type,
                batch.batch_id,
                len(parsed),
            )
            all_events.extend(parsed)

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
        logger.info(
            "published log.batch.parsed: batch_id=%s case_id=%s normalized_events=%d",
            batch.batch_id,
            batch.case_id,
            len(all_events),
        )
    except Exception:
        logger.exception(
            "parser failed: batch_id=%s case_id=%s tenant_id=%s",
            batch.batch_id,
            batch.case_id,
            batch.tenant_id,
        )
        raise


async def main() -> None:
    logger.info(
        "parser-worker starting: topic=%s group=parser-worker kafka=%s",
        KafkaTopics.LOG_BATCH_RECEIVED,
        settings.kafka_bootstrap_servers,
    )
    worker = KafkaConsumerWorker(
        settings,
        KafkaTopics.LOG_BATCH_RECEIVED,
        "parser-worker",
        handle_batch_received,
    )
    await worker.run()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    asyncio.run(main())
