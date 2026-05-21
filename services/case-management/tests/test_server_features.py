from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient


def _make_case(**kwargs):
    case = MagicMock()
    case.id = kwargs.get("id", "case-1")
    case.tenant_id = kwargs.get("tenant_id", "tenant-1")
    case.title = kwargs.get("title", "log-insights:DB_CONN.REFUSED.V1")
    case.status = kwargs.get("status", "open")
    case.device_id = kwargs.get("device_id")
    case.app_version = kwargs.get("app_version", "1.0")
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


def test_list_cases_filters_passed_to_repository(client) -> None:
    test_client, _ = client
    case = _make_case()
    with patch(
        "app.repositories.case_repository.CaseRepository.list",
        new_callable=AsyncMock,
        return_value=[case],
    ) as mock_list:
        resp = test_client.get(
            "/api/v1/cases",
            params={"status": "open", "product": "log-insights", "error_id": "E1"},
            headers={"X-Tenant-ID": "tenant-1"},
        )
    assert resp.status_code == 200
    mock_list.assert_awaited_once_with(
        status="open", product="log-insights", error_id="E1", limit=50
    )


def test_device_register_upsert_existing(client) -> None:
    test_client, session = client
    device = MagicMock()
    device.id = "dev-existing"
    device.hostname = "host1"
    result = MagicMock()
    result.scalar_one_or_none.return_value = device
    session.execute = AsyncMock(return_value=result)
    session.commit = AsyncMock()

    with patch("app.main.ensure_tenant", new_callable=AsyncMock), patch(
        "app.main.audit", new_callable=AsyncMock
    ):
        resp = test_client.post(
            "/api/v1/devices",
            json={
                "device_id": "dev-existing",
                "hostname": "host1",
                "os": "macos",
                "os_version": "14",
                "agent_version": "1.0",
            },
            headers={"X-Tenant-ID": "tenant-1"},
        )
    assert resp.status_code == 200
    assert resp.json()["device_id"] == "dev-existing"
    assert resp.json()["created"] is False


def test_device_heartbeat(client) -> None:
    test_client, session = client
    device = MagicMock()
    device.id = "dev-1"
    device.last_seen_at = datetime.utcnow()
    result = MagicMock()
    result.scalar_one_or_none.return_value = device
    session.execute = AsyncMock(return_value=result)
    session.commit = AsyncMock()

    resp = test_client.post(
        "/api/v1/devices/dev-1/heartbeat",
        headers={"X-Tenant-ID": "tenant-1"},
    )
    assert resp.status_code == 200
    assert resp.json()["device_id"] == "dev-1"


def test_case_detail_not_found(client) -> None:
    test_client, session = client
    result = MagicMock()
    result.scalar_one_or_none.return_value = None
    session.execute = AsyncMock(return_value=result)
    resp = test_client.get(
        "/api/v1/cases/missing/detail",
        headers={"X-Tenant-ID": "tenant-1"},
    )
    assert resp.status_code == 404
