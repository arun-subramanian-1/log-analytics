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


def test_create_case(client) -> None:
    test_client, session = client
    case = _make_case()
    session.commit = AsyncMock()
    session.refresh = AsyncMock()
    with (
        patch("app.main.ensure_tenant", new_callable=AsyncMock),
        patch("app.main.audit", new_callable=AsyncMock),
        patch(
            "app.repositories.case_repository.CaseRepository.create",
            new_callable=AsyncMock,
            return_value=case,
        ),
    ):
        resp = test_client.post(
            "/api/v1/cases",
            json={"title": "VPN drops", "app_version": "1.4.2"},
            headers={"X-Tenant-ID": "tenant-1", "X-User-ID": "analyst"},
        )
    assert resp.status_code == 200
    assert resp.json()["id"] == "case-1"


def test_list_cases_via_repository(client) -> None:
    test_client, _session = client
    case = _make_case()
    with patch(
        "app.repositories.case_repository.CaseRepository.list",
        new_callable=AsyncMock,
        return_value=[case],
    ):
        resp = test_client.get("/api/v1/cases", headers={"X-Tenant-ID": "tenant-1"})
    assert resp.status_code == 200
    assert resp.json()[0]["title"] == "VPN drops"


def test_get_case_not_found(client) -> None:
    test_client, session = client
    result = MagicMock()
    result.scalar_one_or_none.return_value = None
    session.execute = AsyncMock(return_value=result)
    resp = test_client.get("/api/v1/cases/missing", headers={"X-Tenant-ID": "tenant-1"})
    assert resp.status_code == 404


def test_get_case_found(client) -> None:
    test_client, session = client
    case = _make_case()
    result = MagicMock()
    result.scalar_one_or_none.return_value = case
    session.execute = AsyncMock(return_value=result)
    resp = test_client.get("/api/v1/cases/case-1", headers={"X-Tenant-ID": "tenant-1"})
    assert resp.status_code == 200
    assert resp.json()["id"] == "case-1"
