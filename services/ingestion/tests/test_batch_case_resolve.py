from unittest.mock import AsyncMock, MagicMock, patch


def test_upload_batch_resolves_case_from_error_id(ingestion_client) -> None:
    test_client, producer = ingestion_client
    with (
        patch("app.main.upload_bytes", return_value="s3://bucket/key"),
        patch("app.main.compute_checksum", return_value="abc123"),
        patch("app.main.idempotency_check", new_callable=AsyncMock, return_value=True),
        patch("app.main.resolve_case_id_for_error", new_callable=AsyncMock, return_value="case-resolved"),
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
            data={"error_id": "DB_CONN.REFUSED.V1", "product": "log-insights", "log_type": "raw_text"},
            files={"file": ("app.log", b"log", "text/plain")},
            headers={"X-Tenant-ID": "tenant-1"},
        )

    assert resp.status_code == 200
    body = resp.json()
    assert body["case_id"] == "case-resolved"
    producer.publish.assert_awaited_once()


def test_upload_batch_requires_case_or_error_id(ingestion_client) -> None:
    test_client, _ = ingestion_client
    resp = test_client.post(
        "/api/v1/batches/upload",
        data={"log_type": "raw_text"},
        files={"file": ("app.log", b"log", "text/plain")},
        headers={"X-Tenant-ID": "tenant-1"},
    )
    assert resp.status_code == 400
