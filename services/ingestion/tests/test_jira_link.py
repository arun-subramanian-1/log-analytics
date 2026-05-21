from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest

from app.jira_link import resolve_jira_link
from portal_shared.config import Settings


@pytest.fixture
def settings() -> Settings:
    return Settings(
        case_management_url="http://case-mgmt",
        connector_hub_url="http://connector-hub",
    )


@pytest.mark.asyncio
async def test_resolve_jira_returns_existing_link(settings: Settings) -> None:
    existing = MagicMock()
    existing.status_code = 200
    existing.json.return_value = {"jira_url": "https://jira.example/ABC-1"}

    with patch("app.jira_link.httpx.AsyncClient") as cls:
        client = AsyncMock()
        client.__aenter__.return_value = client
        client.get = AsyncMock(return_value=existing)
        cls.return_value = client

        url, linked, err = await resolve_jira_link(
            settings,
            case_id="c1",
            tenant_id="t1",
            product="p",
            error_id="E1",
        )

    assert url == "https://jira.example/ABC-1"
    assert linked is True
    assert err is None
    client.post.assert_not_called()


@pytest.mark.asyncio
async def test_resolve_jira_calls_hub_when_not_stored(settings: Settings) -> None:
    missing = MagicMock()
    missing.status_code = 404
    hub = MagicMock()
    hub.status_code = 200
    hub.json.return_value = {"jira_url": "https://jira.example/NEW-2", "linked": True}

    with patch("app.jira_link.httpx.AsyncClient") as cls:
        client = AsyncMock()
        client.__aenter__.return_value = client
        client.get = AsyncMock(return_value=missing)
        client.post = AsyncMock(return_value=hub)
        cls.return_value = client

        url, linked, err = await resolve_jira_link(
            settings,
            case_id="c1",
            tenant_id="t1",
            product="p",
            error_id="E1",
        )

    assert url == "https://jira.example/NEW-2"
    assert linked is True
    assert err is None


@pytest.mark.asyncio
async def test_resolve_jira_hub_failure_returns_error(settings: Settings) -> None:
    missing = MagicMock()
    missing.status_code = 404

    with patch("app.jira_link.httpx.AsyncClient") as cls:
        client = AsyncMock()
        client.__aenter__.return_value = client
        client.get = AsyncMock(return_value=missing)
        client.post = AsyncMock(side_effect=httpx.ConnectError("down"))
        cls.return_value = client

        url, linked, err = await resolve_jira_link(
            settings,
            case_id="c1",
            tenant_id="t1",
            product="p",
            error_id="E1",
        )

    assert url is None
    assert linked is False
    assert err is not None
