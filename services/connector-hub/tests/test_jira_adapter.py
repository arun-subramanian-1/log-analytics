from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from app.adapters.jira import JiraConfig, ensure_jira_issue


@pytest.mark.asyncio
async def test_ensure_jira_returns_existing_from_search() -> None:
    config = JiraConfig(
        base_url="https://example.atlassian.net",
        email="u@example.com",
        api_token="token",
    )

    search_resp = MagicMock()
    search_resp.status_code = 200
    search_resp.raise_for_status = MagicMock()
    search_resp.json.return_value = {"issues": [{"key": "EAR-9"}]}

    with patch("httpx.AsyncClient") as cls:
        client = AsyncMock()
        cls.return_value.__aenter__.return_value = client
        client.post = AsyncMock(return_value=search_resp)

        ref = await ensure_jira_issue(
            tenant_id="t1",
            case_id="case-1",
            product="log-insights",
            error_id="DB_CONN.REFUSED.V1",
            config=config,
        )

    assert ref is not None
    assert ref.key == "EAR-9"
    assert ref.created is False
    client.post.assert_awaited_once()


@pytest.mark.asyncio
async def test_ensure_jira_creates_when_not_found() -> None:
    config = JiraConfig(
        base_url="https://example.atlassian.net",
        email="u@example.com",
        api_token="token",
    )

    search_resp = MagicMock()
    search_resp.status_code = 200
    search_resp.raise_for_status = MagicMock()
    search_resp.json.return_value = {"issues": []}

    create_resp = MagicMock()
    create_resp.status_code = 201
    create_resp.raise_for_status = MagicMock()
    create_resp.json.return_value = {"key": "EAR-10"}

    with patch("httpx.AsyncClient") as cls:
        client = AsyncMock()
        cls.return_value.__aenter__.return_value = client
        client.post = AsyncMock(side_effect=[search_resp, create_resp])

        ref = await ensure_jira_issue(
            tenant_id="t1",
            case_id="case-1",
            product="log-insights",
            error_id="NEW.ERROR.V1",
            config=config,
        )

    assert ref is not None
    assert ref.key == "EAR-10"
    assert ref.created is True


@pytest.mark.asyncio
async def test_search_falls_back_to_legacy_endpoint_on_404() -> None:
    config = JiraConfig(
        base_url="https://example.atlassian.net",
        email="u@example.com",
        api_token="token",
    )
    jql_404 = MagicMock()
    jql_404.status_code = 404

    legacy_resp = MagicMock()
    legacy_resp.status_code = 200
    legacy_resp.raise_for_status = MagicMock()
    legacy_resp.json.return_value = {"issues": [{"key": "EAR-2"}]}

    with patch("httpx.AsyncClient") as cls:
        client = AsyncMock()
        cls.return_value.__aenter__.return_value = client
        client.post = AsyncMock(return_value=jql_404)
        client.get = AsyncMock(return_value=legacy_resp)

        from app.adapters.jira import search_issue_by_labels

        key = await search_issue_by_labels(
            client,
            config,
            project_key="EAR",
            labels=["panw-portal", "portal-tenant-t1"],
        )
    assert key == "EAR-2"


def test_ensure_jira_not_configured_returns_none() -> None:
    import asyncio

    with patch.dict("os.environ", {}, clear=True):
        assert asyncio.run(
            ensure_jira_issue(
                tenant_id="t1",
                case_id="c1",
                product="p",
                error_id="E",
                config=None,
            )
        ) is None
