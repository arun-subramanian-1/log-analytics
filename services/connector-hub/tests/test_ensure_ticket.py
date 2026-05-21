from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient


def test_health_reports_jira_configured() -> None:
    from app.main import app

    with patch("app.main.JiraConfig.from_env", return_value=MagicMock()):
        with TestClient(app) as test_client:
            resp = test_client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["service"] == "connector-hub"
    assert resp.json()["jira_configured"] == "true"


def test_ensure_ticket_returns_stored_link() -> None:
    stored = MagicMock()
    stored.status_code = 200
    stored.json.return_value = {
        "jira_key": "EAR-1",
        "jira_url": "https://x.atlassian.net/browse/EAR-1",
        "case_id": "case-1",
    }

    with patch("app.main.httpx.AsyncClient") as cls:
        client = AsyncMock()
        cls.return_value.__aenter__.return_value = client
        client.get = AsyncMock(return_value=stored)

        from app.main import app

        with TestClient(app) as test_client:
            resp = test_client.post(
                "/internal/v1/tickets/ensure",
                json={
                    "case_id": "case-1",
                    "product": "log-insights",
                    "error_id": "DB_CONN.REFUSED.V1",
                },
                headers={"X-Tenant-ID": "tenant-1"},
            )

    assert resp.status_code == 200
    data = resp.json()
    assert data["jira_key"] == "EAR-1"
    assert data["linked"] is True
    assert data["created"] is False


def test_ensure_ticket_creates_and_registers() -> None:
    from app.adapters.jira import JiraIssueRef

    ref = JiraIssueRef(
        key="EAR-99",
        url="https://x.atlassian.net/browse/EAR-99",
        created=True,
    )
    register_resp = MagicMock()
    register_resp.raise_for_status = MagicMock()

    with (
        patch("app.main._get_stored_jira", new_callable=AsyncMock, return_value=None),
        patch("app.main.ensure_jira_issue", new_callable=AsyncMock, return_value=ref),
        patch("app.main.httpx.AsyncClient") as cls,
    ):
        client = AsyncMock()
        cls.return_value.__aenter__.return_value = client
        client.post = AsyncMock(return_value=register_resp)

        from app.main import app

        with TestClient(app) as test_client:
            resp = test_client.post(
                "/internal/v1/tickets/ensure",
                json={
                    "case_id": "case-2",
                    "product": "log-insights",
                    "error_id": "NEW.ERR.V1",
                    "message": "timeout",
                },
                headers={"X-Tenant-ID": "tenant-1"},
            )

    assert resp.status_code == 200
    data = resp.json()
    assert data["jira_key"] == "EAR-99"
    assert data["created"] is True
    assert data["linked"] is True


def test_ensure_ticket_unconfigured_jira() -> None:
    with (
        patch("app.main._get_stored_jira", new_callable=AsyncMock, return_value=None),
        patch("app.main.ensure_jira_issue", new_callable=AsyncMock, return_value=None),
    ):
        from app.main import app

        with TestClient(app) as test_client:
            resp = test_client.post(
                "/internal/v1/tickets/ensure",
                json={
                    "case_id": "case-1",
                    "product": "log-insights",
                    "error_id": "E1",
                },
                headers={"X-Tenant-ID": "tenant-1"},
            )
    assert resp.status_code == 200
    assert resp.json()["linked"] is False
