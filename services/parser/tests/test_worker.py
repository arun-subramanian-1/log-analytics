from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from portal_shared.events import LogBatchReceivedEvent
from portal_shared.models import LogBatchMetadata, LogType


@pytest.mark.asyncio
async def test_handle_batch_received_parses_and_publishes() -> None:
    from app.worker import handle_batch_received

    batch = LogBatchMetadata(
        batch_id="b1",
        case_id="c1",
        tenant_id="t1",
        s3_uri="s3://bucket/path/key.log",
        checksum="abc",
        log_types=[LogType.RAW_TEXT],
    )
    payload = LogBatchReceivedEvent(batch=batch, tenant_id="t1").model_dump(mode="json")

    mock_producer = AsyncMock()
    mock_cm = AsyncMock()
    mock_cm.__aenter__.return_value = mock_producer

    with (
        patch("app.worker.download_bytes", return_value=b"2024-01-15T10:00:01Z ERROR module=Auth error_code=E1 fail"),
        patch("app.worker.kafka_producer", return_value=mock_cm),
    ):
        await handle_batch_received(payload)

    mock_producer.publish.assert_awaited_once()
    published = mock_producer.publish.await_args.args[1]
    assert published.event_count >= 1


def test_parse_s3_uri() -> None:
    from app.worker import _parse_s3_uri

    assert _parse_s3_uri("s3://my-bucket/tenant/case/file.log") == ("my-bucket", "tenant/case/file.log")


@pytest.mark.asyncio
async def test_worker_main_invokes_consumer() -> None:
    from app import worker

    mock_worker = AsyncMock()
    with patch.object(worker, "KafkaConsumerWorker", return_value=mock_worker):
        await worker.main()
    mock_worker.run.assert_awaited_once()
