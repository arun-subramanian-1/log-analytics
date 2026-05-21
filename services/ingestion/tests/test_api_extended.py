from unittest.mock import AsyncMock, MagicMock, patch

import httpx


def test_health(ingestion_client) -> None:
    test_client, _ = ingestion_client
    assert test_client.get("/health").json()["service"] == "ingestion"


def test_agent_register(ingestion_client) -> None:
    test_client, _ = ingestion_client
    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {"device_id": "d1"}

    with patch("httpx.AsyncClient") as cls:
        client = AsyncMock()
        cls.return_value.__aenter__.return_value = client
        client.post.return_value = mock_resp
        resp = test_client.post(
            "/api/v1/agent/register",
            json={
                "tenant_id": "t1",
                "hostname": "host",
                "os": "macos",
                "os_version": "14",
                "agent_version": "1.0",
            },
        )
    assert resp.status_code == 200
    assert resp.json()["device_id"] == "d1"


def test_upload_duplicate_batch(ingestion_client) -> None:
    test_client, _ = ingestion_client
    with patch("app.main.idempotency_check", new_callable=AsyncMock, return_value=False):
        resp = test_client.post(
            "/api/v1/batches/upload",
            data={"case_id": "c1", "log_type": "raw_text"},
            files={"file": ("a.log", b"line", "text/plain")},
            headers={"X-Tenant-ID": "t1"},
        )
    assert resp.status_code == 409


def test_poll_commands(ingestion_client) -> None:
    test_client, _ = ingestion_client
    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = [{"request_id": "r1"}]

    with patch("httpx.AsyncClient") as cls:
        client = AsyncMock()
        cls.return_value.__aenter__.return_value = client
        client.get.return_value = mock_resp
        resp = test_client.get("/api/v1/devices/d1/commands", headers={"X-Tenant-ID": "t1"})
    assert resp.status_code == 200
    assert resp.json()[0]["request_id"] == "r1"


def test_upload_artifact_publishes(ingestion_client) -> None:
    test_client, producer = ingestion_client
    with patch("app.main.upload_bytes", return_value="s3://artifacts/key"):
        resp = test_client.post(
            "/api/v1/collection/req-1/artifact",
            data={"device_id": "d1", "case_id": "c1"},
            files={"file": ("bundle.zip", b"zip", "application/zip")},
            headers={"X-Tenant-ID": "t1"},
        )
    assert resp.status_code == 200
    producer.publish.assert_awaited()
