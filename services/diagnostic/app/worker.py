import asyncio

from portal_shared.config import get_settings
from portal_shared.events import KafkaTopics
from portal_shared.kafka_client import KafkaConsumerWorker

from app.agents import DiagnosticAgentOrchestrator, context_from_kafka_payload

settings = get_settings()


async def handle_diagnostic_trigger(payload: dict) -> None:
    ctx = context_from_kafka_payload(payload)
    orchestrator = DiagnosticAgentOrchestrator(settings)
    result = await orchestrator.run(ctx)
    await orchestrator.apply_side_effects(result)
    await orchestrator.publish_completed(result)


async def main() -> None:
    worker = KafkaConsumerWorker(
        settings,
        KafkaTopics.DIAGNOSTIC_REQUESTED,
        "diagnostic-worker",
        handle_diagnostic_trigger,
    )
    await worker.run()


if __name__ == "__main__":
    asyncio.run(main())
