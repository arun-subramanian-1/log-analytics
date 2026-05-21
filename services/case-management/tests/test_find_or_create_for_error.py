from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient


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


def test_find_or_create_for_error(client) -> None:
    test_client, session = client
    from datetime import datetime
    from unittest.mock import MagicMock

    case = MagicMock()
    case.id = "case-err-1"
    case.tenant_id = "tenant-1"
    case.title = "prod:ERR.V1"
    case.status = "open"
    case.device_id = None
    case.app_version = "1.0"
    case.created_at = datetime.utcnow()
    case.updated_at = datetime.utcnow()

    session.commit = AsyncMock()

    with (
        patch("app.main.ensure_tenant", new_callable=AsyncMock),
        patch(
            "app.repositories.case_repository.CaseRepository.find_or_create_for_error",
            new_callable=AsyncMock,
            return_value=(case, True),
        ),
    ):
        resp = test_client.post(
            "/api/v1/cases/find-or-create-for-error",
            json={"product": "enterprise-workspace", "error_id": "AUTH_TIMEOUT.V1", "app_version": "1.4.2"},
            headers={"X-Tenant-ID": "tenant-1"},
        )
    assert resp.status_code == 200
    assert resp.json()["case_id"] == "case-err-1"
    assert resp.json()["created"] is True
