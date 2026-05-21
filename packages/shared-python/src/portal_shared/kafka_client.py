import json
from typing import Any, Callable, Optional, TypeVar

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
from pydantic import BaseModel

from portal_shared.config import Settings

T = TypeVar("T", bound=BaseModel)


class KafkaProducerClient:
    def __init__(self, settings: Settings):
        self._settings = settings
        self._producer: Optional[AIOKafkaProducer] = None

    async def start(self) -> None:
        self._producer = AIOKafkaProducer(
            bootstrap_servers=self._settings.kafka_bootstrap_servers,
            value_serializer=lambda v: json.dumps(v).encode("utf-8"),
        )
        await self._producer.start()

    async def stop(self) -> None:
        if self._producer:
            await self._producer.stop()

    async def publish(self, topic: str, event: BaseModel, key: Optional[str] = None) -> None:
        if not self._producer:
            raise RuntimeError("Producer not started")
        payload = event.model_dump(mode="json")
        await self._producer.send_and_wait(
            topic,
            value=payload,
            key=key.encode("utf-8") if key else None,
        )


class KafkaConsumerWorker:
    def __init__(
        self,
        settings: Settings,
        topic: str,
        group_id: str,
        handler: Callable[[dict[str, Any]], Any],
    ):
        self._settings = settings
        self._topic = topic
        self._group_id = group_id
        self._handler = handler
        self._consumer: Optional[AIOKafkaConsumer] = None

    async def run(self) -> None:
        self._consumer = AIOKafkaConsumer(
            self._topic,
            bootstrap_servers=self._settings.kafka_bootstrap_servers,
            group_id=self._group_id,
            value_deserializer=lambda v: json.loads(v.decode("utf-8")),
            auto_offset_reset="earliest",
        )
        await self._consumer.start()
        try:
            async for msg in self._consumer:
                await self._handler(msg.value)
        finally:
            await self._consumer.stop()
