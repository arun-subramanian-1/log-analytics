from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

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


def test_get_jira_link_not_found(client) -> None:
    test_client, session = client
    result = MagicMock()
    result.scalar_one_or_none.return_value = None
    session.execute = AsyncMock(return_value=result)

    resp = test_client.get(
        "/api/v1/cases/case-1/jira",
        headers={"X-Tenant-ID": "tenant-1"},
    )
    assert resp.status_code == 404


def test_register_external_ticket_idempotent(client) -> None:
    test_client, session = client
    existing = MagicMock()
    existing.external_key = "EAR-1"
    existing.external_url = "https://x.atlassian.net/browse/EAR-1"

    result = MagicMock()
    result.scalar_one_or_none.return_value = existing
    session.execute = AsyncMock(return_value=result)

    with patch("app.main.ensure_tenant", new_callable=AsyncMock):
        resp = test_client.post(
            "/internal/v1/cases/case-1/external-tickets",
            json={
                "provider": "jira",
                "external_key": "EAR-1",
                "external_url": "https://x.atlassian.net/browse/EAR-1",
                "product": "log-insights",
                "error_id": "E1",
            },
            headers={"X-Tenant-ID": "tenant-1"},
        )
    assert resp.status_code == 200
    assert resp.json()["jira_key"] == "EAR-1"
    session.add.assert_not_called()
