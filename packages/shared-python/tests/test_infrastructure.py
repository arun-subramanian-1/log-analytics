"""Coverage for kafka, s3, redis, factories, saga, observability, agents."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from portal_shared.agents.base import AgentContext, AgentStepResult, BaseAgent
from portal_shared.agents.tools import AgentToolkit
from portal_shared.config import Settings, get_settings
from portal_shared.events import AuditEvent
from portal_shared.factories import kafka_producer, shutdown_kafka_producers
from portal_shared.kafka_client import KafkaConsumerWorker, KafkaProducerClient
from portal_shared.models import EvidenceItem
from portal_shared import ports
from portal_shared.saga import CaseLifecycleSaga, CaseLifecycleState


class _EchoAgent(BaseAgent):
    name = "echo"

    async def run(self, ctx: AgentContext) -> AgentStepResult:
        return AgentStepResult(agent_name=self.name, success=True, output={"case": ctx.case_id})


@pytest.mark.asyncio
async def test_kafka_producer_publish() -> None:
    settings = get_settings()
    client = KafkaProducerClient(settings)
    mock_producer = AsyncMock()
    client._producer = mock_producer

    await client.publish(
        "topic",
        AuditEvent(tenant_id="t1", user_id="u1", action="x", resource_type="c", resource_id="1"),
    )
    mock_producer.send_and_wait.assert_awaited_once()

    await client.stop()
    mock_producer.stop.assert_awaited_once()


@pytest.mark.asyncio
async def test_kafka_producer_requires_start() -> None:
    with pytest.raises(RuntimeError, match="not started"):
        await KafkaProducerClient(get_settings()).publish(
            "t", AuditEvent(tenant_id="t1", user_id=None, action="a", resource_type="c", resource_id="1")
        )


@pytest.mark.asyncio
async def test_kafka_factory_reuses_pool() -> None:
    import portal_shared.factories as factories

    factories._producer_pool.clear()
    settings = get_settings()
    with patch.object(KafkaProducerClient, "start", new_callable=AsyncMock) as mock_start:
        async with kafka_producer(settings) as p1:
            async with kafka_producer(settings) as p2:
                assert p1 is p2
        mock_start.assert_awaited_once()
    await shutdown_kafka_producers()
    assert not factories._producer_pool


@pytest.mark.asyncio
async def test_kafka_consumer_worker_invokes_handler() -> None:
    settings = get_settings()
    handler = AsyncMock()
    worker = KafkaConsumerWorker(settings, "topic", "group", handler)

    mock_consumer = AsyncMock()

    async def one_message():
        msg = MagicMock()
        msg.value = {"case_id": "c1"}
        yield msg

    mock_consumer.__aiter__ = lambda self: one_message()
    with patch("portal_shared.kafka_client.AIOKafkaConsumer", return_value=mock_consumer):
        await worker.run()

    handler.assert_awaited_once_with({"case_id": "c1"})
    mock_consumer.start.assert_awaited_once()
    mock_consumer.stop.assert_awaited_once()


def test_s3_upload_download_and_presign() -> None:
    from portal_shared.s3_client import compute_checksum, download_bytes, generate_presigned_upload_url, upload_bytes

    settings = get_settings()
    mock_client = MagicMock()
    mock_client.get_object.return_value = {"Body": MagicMock(read=lambda: b"hello")}
    mock_client.generate_presigned_url.return_value = "https://signed"

    with patch("portal_shared.s3_client.get_s3_client", return_value=mock_client):
        uri = upload_bytes(settings, "bucket", "key", b"data", "text/plain")
        assert uri == "s3://bucket/key"
        assert download_bytes(settings, "bucket", "key") == b"hello"
        url = generate_presigned_upload_url(settings, "bucket", "key")
        assert url == "https://signed"

    assert compute_checksum(b"abc") == compute_checksum(b"abc")


@pytest.mark.asyncio
async def test_redis_cache_and_idempotency() -> None:
    from portal_shared.redis_client import cache_get, cache_set, get_redis, idempotency_check

    settings = get_settings()
    mock_redis = AsyncMock()
    mock_redis.get.return_value = "cached"
    mock_redis.setex = AsyncMock()
    mock_redis.set.return_value = True

    with patch("portal_shared.redis_client._pool", None), patch(
        "portal_shared.redis_client.redis.from_url", return_value=mock_redis
    ):
        assert await cache_get(settings, "k") == "cached"
        await cache_set(settings, "k", "v")
        assert await idempotency_check(settings, "idem-1") is True
        r = await get_redis(settings)
        assert r is mock_redis


def test_saga_lifecycle_transitions() -> None:
    saga = CaseLifecycleSaga(case_id="c1", tenant_id="t1")
    assert saga.on_batch_received() == CaseLifecycleState.INGESTING
    assert saga.on_correlated(resolved=True) == CaseLifecycleState.RESOLVED
    saga.state = CaseLifecycleState.OPEN
    assert saga.on_correlated(resolved=False) == CaseLifecycleState.ANALYZING
    assert saga.on_needs_collection() == CaseLifecycleState.NEEDS_COLLECTION


def test_observability_disabled_and_enabled() -> None:
    from portal_shared import observability

    observability._tracer = None
    observability._fastapi_apps.clear()
    observability._httpx_instrumented = False

    disabled = Settings(otel_enabled=False, service_name="test-svc")
    tracer = observability.setup_observability(disabled)
    assert tracer is not None
    assert disabled.resolved_otel_service_name == "test-svc"

    enabled = Settings(
        otel_enabled=True,
        otel_traces_exporter="console",
        service_name="svc",
    )
    observability.setup_observability(enabled)

    none_exporter = Settings(otel_enabled=True, otel_traces_exporter="none")
    assert observability._create_span_exporter(none_exporter) is None

    with patch.dict("os.environ", {"OTEL_RESOURCE_ATTRIBUTES": "team=portal,region=us"}):
        resource = observability._build_resource(Settings(otel_enabled=True, service_name="x"))
        assert resource.attributes.get("team") == "portal"

    mock_app = MagicMock()
    observability.instrument_fastapi(mock_app, disabled)
    observability.instrument_fastapi(mock_app, enabled)
    observability.instrument_httpx()
    observability.instrument_httpx()

    assert observability.get_tracer() is not None


@pytest.mark.asyncio
async def test_run_in_span_async() -> None:
    from portal_shared.observability import run_in_span_async

    async def work():
        return 42

    assert await run_in_span_async("test-span", work, {"k": "v"}) == 42


def test_run_in_span_sync() -> None:
    from portal_shared.observability import run_in_span

    assert run_in_span("sync-span", lambda: 7, {"a": 1}) == 7


@pytest.mark.asyncio
async def test_agent_toolkit_and_base_agent() -> None:
    settings = get_settings()
    toolkit = AgentToolkit(settings)

    mock_resp = MagicMock(status_code=200, text='{"playbook_id": "pb1"}')
    mock_resp.json.return_value = {"playbook_id": "pb1"}

    with patch("httpx.AsyncClient") as cls:
        client = AsyncMock()
        cls.return_value.__aenter__.return_value = client
        client.get.return_value = mock_resp
        assert await toolkit.match_playbook(error_code="E1") == {"playbook_id": "pb1"}

        mock_resp.json.return_value = [{"id": "ev1"}]
        assert await toolkit.fetch_evidence_templates("E1") == [{"id": "ev1"}]

        mock_resp.json.return_value = [{"id": "pb1"}]
        assert await toolkit.fetch_playbooks() == [{"id": "pb1"}]

    agent = _EchoAgent(settings)
    result = await agent.run(AgentContext(case_id="c1", tenant_id="t1"))
    assert result.success
    assert result.output["case"] == "c1"


def test_ports_import() -> None:
    assert ports is not None


def test_get_settings_cached() -> None:
    get_settings.cache_clear()
    a = get_settings()
    b = get_settings()
    assert a is b


def test_resolved_otel_service_name_prefers_override() -> None:
    s = Settings.model_construct(service_name="svc", otel_service_name="custom-svc")
    assert s.resolved_otel_service_name == "custom-svc"
    assert Settings(service_name="svc").resolved_otel_service_name == "svc"
