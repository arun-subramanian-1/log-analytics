from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient


def _make_case(**kwargs):
    case = MagicMock()
    case.id = kwargs.get("id", "case-1")
    case.tenant_id = kwargs.get("tenant_id", "tenant-1")
    case.title = kwargs.get("title", "VPN drops")
    case.status = kwargs.get("status", "open")
    case.device_id = kwargs.get("device_id")
    case.app_version = kwargs.get("app_version", "1.4.2")
    case.created_at = kwargs.get("created_at", datetime.utcnow())
    case.updated_at = kwargs.get("updated_at", datetime.utcnow())
    return case


@pytest.fixture
def client():
    session = AsyncMock()

    async def override_db():
        yield session

    from app.main import app, db_with_tenant

    app.dependency_overrides[db_with_tenant] = override_db
    with TestClient(app) as c:
        yield c, session
    app.dependency_overrides.clear()


def test_health(client) -> None:
    test_client, _ = client
    assert test_client.get("/health").json()["service"] == "case-management"


def test_update_case_status(client) -> None:
    test_client, session = client
    case = _make_case()
    result = MagicMock()
    result.scalar_one_or_none.return_value = case
    session.execute = AsyncMock(return_value=result)
    session.commit = AsyncMock()

    resp = test_client.patch(
        "/api/v1/cases/case-1/status",
        params={"status": "analyzing"},
        headers={"X-Tenant-ID": "tenant-1"},
    )
    assert resp.status_code == 200
    assert resp.json()["status"] == "analyzing"


def test_register_and_list_devices(client) -> None:
    test_client, session = client
    session.commit = AsyncMock()
    register_result = MagicMock()
    register_result.scalar_one_or_none.return_value = None
    session.execute = AsyncMock(return_value=register_result)
    with patch("app.main.ensure_tenant", new_callable=AsyncMock), patch(
        "app.main.audit", new_callable=AsyncMock
    ):
        reg = test_client.post(
            "/api/v1/devices",
            json={
                "hostname": "host1",
                "os": "macos",
                "os_version": "14",
                "agent_version": "1.0",
            },
            headers={"X-Tenant-ID": "tenant-1"},
        )
    assert reg.status_code == 200
    assert "device_id" in reg.json()

    device = MagicMock(
        id="d1",
        hostname="host1",
        os="macos",
        agent_version="1.0",
        last_seen_at=datetime.utcnow(),
    )
    list_result = MagicMock()
    list_result.scalars.return_value.all.return_value = [device]
    session.execute = AsyncMock(return_value=list_result)
    listed = test_client.get("/api/v1/devices", headers={"X-Tenant-ID": "tenant-1"})
    assert listed.status_code == 200
    assert listed.json()[0]["hostname"] == "host1"


def test_register_batch_and_collection_flow(client) -> None:
    test_client, session = client
    session.commit = AsyncMock()

    batch_resp = test_client.post(
        "/api/v1/cases/case-1/batches",
        json={"batch_id": "b1", "s3_uri": "s3://x", "checksum": "abc", "log_types": ["raw_text"]},
        headers={"X-Tenant-ID": "tenant-1"},
    )
    assert batch_resp.status_code == 200

    coll = test_client.post(
        "/api/v1/collection-requests",
        json={"case_id": "case-1", "device_id": "d1", "manifest": {"items": []}},
        headers={"X-Tenant-ID": "tenant-1"},
    )
    assert coll.status_code == 200

    req = MagicMock(id="r1", status="queued", manifest={}, artifact_s3_uri=None)
    result = MagicMock()
    result.scalars.return_value.all.return_value = [req]
    session.execute = AsyncMock(return_value=result)

    listed = test_client.get("/api/v1/cases/case-1/collection-requests", headers={"X-Tenant-ID": "tenant-1"})
    assert listed.status_code == 200
    assert listed.json()[0]["id"] == "r1"

    pending = test_client.get("/api/v1/devices/d1/pending-commands", headers={"X-Tenant-ID": "tenant-1"})
    assert pending.status_code == 200


def test_list_device_events(client) -> None:
    test_client, session = client
    from datetime import datetime

    event = MagicMock(
        id="ev1",
        device_id="d1",
        hostname="host1",
        product="workspace",
        error_id="ERR1",
        case_id="case-1",
        event_type="error_declared",
        app_version="1.0",
        created_at=datetime.utcnow(),
    )
    list_result = MagicMock()
    list_result.scalars.return_value.all.return_value = [event]
    session.execute = AsyncMock(return_value=list_result)

    resp = test_client.get("/api/v1/device-events", headers={"X-Tenant-ID": "tenant-1"})
    assert resp.status_code == 200
    assert resp.json()[0]["hostname"] == "host1"
    assert resp.json()[0]["event_type"] == "error_declared"


def test_save_resolution_updates_case(client) -> None:
    test_client, session = client
    case = _make_case(status="analyzing")
    result = MagicMock()
    result.scalar_one_or_none.return_value = case
    session.execute = AsyncMock(return_value=result)
    session.commit = AsyncMock()

    resp = test_client.post(
        "/api/v1/resolutions",
        params={
            "case_id": "case-1",
            "playbook_id": "pb-1",
            "confidence": 0.9,
            "tier": "rule",
            "signature_hash": "abc",
        },
        headers={"X-Tenant-ID": "tenant-1"},
    )
    assert resp.status_code == 200
    assert case.status == "resolved"
