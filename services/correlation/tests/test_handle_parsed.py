from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from portal_shared.events import LogBatchParsedEvent
from portal_shared.models import FailureSignature, NormalizedEvent


def _event(**kwargs) -> NormalizedEvent:
    defaults = dict(
        event_id="e1",
        batch_id="b1",
        case_id="c1",
        tenant_id="t1",
        timestamp=datetime.utcnow(),
        level="ERROR",
        message="timeout",
        error_code="AUTH_TIMEOUT",
        module="Auth",
    )
    defaults.update(kwargs)
    return NormalizedEvent(**defaults)


@pytest.mark.asyncio
async def test_enrich_source_map_noop_when_present() -> None:
    from app.worker import _enrich_source_map

    evt = _event(source_file="a.py", source_line=1)
    result = await _enrich_source_map(evt)
    assert result.source_file == "a.py"


@pytest.mark.asyncio
async def test_enrich_source_map_fetches_from_kb() -> None:
    from app.worker import _enrich_source_map

    evt = _event(source_file=None)
    mock_resp = MagicMock(status_code=200)
    mock_resp.json.return_value = {"source_file": "Auth.java", "source_line": 42}

    with patch("httpx.AsyncClient") as cls:
        client = AsyncMock()
        cls.return_value.__aenter__.return_value = client
        client.get.return_value = mock_resp
        result = await _enrich_source_map(evt)

    assert result.source_file == "Auth.java"
    assert result.source_line == 42


@pytest.mark.asyncio
async def test_enrich_source_map_swallows_http_error() -> None:
    from app.worker import _enrich_source_map

    evt = _event()
    with patch("httpx.AsyncClient") as cls:
        client = AsyncMock()
        cls.return_value.__aenter__.return_value = client
        client.get.side_effect = httpx.HTTPError("down")
        result = await _enrich_source_map(evt)
    assert result.error_code == "AUTH_TIMEOUT"


@pytest.mark.asyncio
async def test_handle_parsed_indexes_and_publishes() -> None:
    from app.worker import handle_parsed

    parsed = LogBatchParsedEvent(
        batch_id="b1",
        case_id="c1",
        tenant_id="t1",
        events=[_event()],
        event_count=1,
    )
    mock_os = MagicMock()
    mock_os.indices.exists.return_value = False
    mock_producer = AsyncMock()

    with (
        patch("app.worker._get_opensearch", return_value=mock_os),
        patch("app.worker.KafkaProducerClient", return_value=mock_producer),
        patch("app.worker._enrich_source_map", side_effect=lambda e: e),
        patch("httpx.AsyncClient") as http_cls,
    ):
        http = AsyncMock()
        http_cls.return_value.__aenter__.return_value = http
        mock_producer.start = AsyncMock()
        mock_producer.stop = AsyncMock()
        mock_producer.publish = AsyncMock()
        await handle_parsed(parsed.model_dump(mode="json"))

    mock_os.indices.create.assert_called_once()
    mock_os.index.assert_called_once()
    assert mock_producer.publish.await_count >= 1
    http.patch.assert_awaited_once()


def test_ensure_index_skips_when_exists() -> None:
    from app.worker import _ensure_index

    client = MagicMock()
    client.indices.exists.return_value = True
    _ensure_index(client, "idx")
    client.indices.create.assert_not_called()


def test_get_opensearch_https() -> None:
    from app.worker import _get_opensearch

    with patch("app.worker.settings") as s, patch("app.worker.OpenSearch") as os_cls:
        s.opensearch_url = "https://localhost:9200"
        _get_opensearch()
        os_cls.assert_called_once()
        assert os_cls.call_args.kwargs["use_ssl"] is True
