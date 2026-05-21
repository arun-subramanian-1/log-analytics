from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from portal_shared.auth import TokenClaims, create_access_token
from portal_shared.config import get_settings


def _auth_headers() -> dict[str, str]:
    settings = get_settings()
    token = create_access_token(
        settings, TokenClaims(sub="analyst", tenant_id="tenant-1", roles=["support"])
    )
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def client():
    with patch("app.main.instrument_httpx"), patch("app.main.setup_observability"):
        from app.main import app

        with TestClient(app) as c:
            yield c


def test_health(client) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["service"] == "bff"


def test_cases_require_auth(client) -> None:
    assert client.get("/api/v1/cases").status_code == 401


def test_list_cases_with_mocked_facade(client) -> None:
    with patch("app.main.facade.list_cases", new_callable=AsyncMock) as mock_list:
        mock_list.return_value = [{"id": "c1", "title": "VPN"}]
        resp = client.get("/api/v1/cases", headers=_auth_headers())
    assert resp.status_code == 200
    assert resp.json()[0]["id"] == "c1"


def test_create_case_with_mocked_facade(client) -> None:
    with patch("app.main.facade.create_case", new_callable=AsyncMock) as mock_create:
        mock_create.return_value = {"id": "c2", "title": "New"}
        resp = client.post(
            "/api/v1/cases",
            json={"title": "New", "app_version": "1.0"},
            headers=_auth_headers(),
        )
    assert resp.status_code == 200
    assert resp.json()["id"] == "c2"


def test_login_delegates_to_facade(client) -> None:
    with patch("app.main.facade.login", new_callable=AsyncMock) as mock_login:
        mock_login.return_value = {"access_token": "tok", "tenant_id": "t1", "roles": ["support"]}
        resp = client.post(
            "/api/v1/auth/login",
            json={"username": "support", "password": "x", "tenant_id": "t1"},
        )
    assert resp.status_code == 200
    assert resp.json()["access_token"] == "tok"


def test_diagnose_route(client) -> None:
    with patch("app.main.facade.diagnose", new_callable=AsyncMock) as mock_diag:
        mock_diag.return_value = {"case_id": "c1", "hypotheses": []}
        resp = client.post(
            "/api/v1/diagnose/c1?error_code=AUTH_TIMEOUT&module=Auth",
            headers=_auth_headers(),
        )
    assert resp.status_code == 200


def test_ask_agent_route(client) -> None:
    with patch("app.main.facade.ask_agent", new_callable=AsyncMock) as mock_ask:
        mock_ask.return_value = {"answer": "Check VPN", "agent": "analyst_copilot", "case_id": "c1"}
        resp = client.post(
            "/api/v1/cases/c1/ask",
            json={"question": "What happened?"},
            headers=_auth_headers(),
        )
    assert resp.status_code == 200
    assert "answer" in resp.json()
