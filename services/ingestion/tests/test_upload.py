from unittest.mock import AsyncMock, MagicMock, patch


def test_upload_batch_publishes_kafka(ingestion_client) -> None:
    test_client, producer = ingestion_client
    with (
        patch("app.main.upload_bytes", return_value="s3://bucket/key"),
        patch("app.main.compute_checksum", return_value="abc123"),
        patch("app.main.idempotency_check", new_callable=AsyncMock, return_value=True),
        patch("app.main.httpx.AsyncClient") as http_cls,
    ):
        http = AsyncMock()
        http.__aenter__.return_value = http
        reg = MagicMock()
        reg.raise_for_status = MagicMock()
        reg.json.return_value = {"batch_id": "registered"}
        http.post.return_value = reg
        http_cls.return_value = http

        resp = test_client.post(
            "/api/v1/batches/upload",
            data={"case_id": "case-1", "log_type": "raw_text"},
            files={"file": ("app.log", b"2024 ERROR timeout", "text/plain")},
            headers={"X-Tenant-ID": "tenant-1", "X-Device-ID": "dev-1"},
        )

    assert resp.status_code == 200
    body = resp.json()
    assert "batch_id" in body
    assert body["checksum"] == "abc123"
    assert body["case_id"] == "case-1"
    producer.publish.assert_awaited_once()


def test_upload_batch_sets_device_id_on_client_context(ingestion_client) -> None:
    test_client, producer = ingestion_client
    client_ctx_header = (
        '{"tenant_id":"tenant-1","product":"log-insights","version":"1.0.0","device_id":"old"}'
    )
    with (
        patch("app.main.upload_bytes", return_value="s3://bucket/key"),
        patch("app.main.compute_checksum", return_value="abc123"),
        patch("app.main.idempotency_check", new_callable=AsyncMock, return_value=True),
        patch("app.main.httpx.AsyncClient") as http_cls,
    ):
        http = AsyncMock()
        http.__aenter__.return_value = http
        reg = MagicMock()
        reg.raise_for_status = MagicMock()
        http.post.return_value = reg
        http_cls.return_value = http

        resp = test_client.post(
            "/api/v1/batches/upload",
            data={"case_id": "case-1", "log_type": "raw_text"},
            files={"file": ("app.log", b"log line", "text/plain")},
            headers={
                "X-Tenant-ID": "tenant-1",
                "X-Device-ID": "dev-override",
                "X-Client-Context": client_ctx_header,
            },
        )

    assert resp.status_code == 200
    producer.publish.assert_awaited_once()
