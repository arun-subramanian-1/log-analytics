"""Factory + context-manager for Kafka producers (avoids per-message connect/disconnect)."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator, Optional

from portal_shared.config import Settings
from portal_shared.kafka_client import KafkaProducerClient

_producer_pool: dict[str, KafkaProducerClient] = {}


@asynccontextmanager
async def kafka_producer(settings: Settings) -> AsyncIterator[KafkaProducerClient]:
    """Factory Method: reuse a started producer per bootstrap cluster."""
    key = settings.kafka_bootstrap_servers
    client = _producer_pool.get(key)
    if client is None:
        client = KafkaProducerClient(settings)
        await client.start()
        _producer_pool[key] = client
    yield client


async def shutdown_kafka_producers() -> None:
    for client in list(_producer_pool.values()):
        await client.stop()
    _producer_pool.clear()
