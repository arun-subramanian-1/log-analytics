from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.facade import PortalFacade
from portal_shared.auth import TokenClaims
from portal_shared.config import Settings


@pytest.mark.asyncio
async def test_facade_login_delegates_to_auth_adapter() -> None:
    settings = Settings()
    facade = PortalFacade(settings)
    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {"access_token": "tok", "tenant_id": "t1", "roles": ["support"]}

    with patch("app.facade.httpx.AsyncClient") as client_cls:
        client = AsyncMock()
        client.__aenter__.return_value = client
        client.post.return_value = mock_resp
        client_cls.return_value = client
        result = await facade.login("user", "pass", "t1")

    assert result["access_token"] == "tok"
    client.post.assert_awaited_once()


@pytest.mark.asyncio
async def test_facade_list_cases_forwards_tenant_header() -> None:
    settings = Settings()
    facade = PortalFacade(settings)
    user = TokenClaims(sub="analyst", tenant_id="tenant-1", roles=["support"])
    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = [{"id": "c1"}]

    with patch("app.facade.httpx.AsyncClient") as client_cls:
        client = AsyncMock()
        client.__aenter__.return_value = client
        client.get.return_value = mock_resp
        client_cls.return_value = client
        cases = await facade.list_cases(user)

    assert cases == [{"id": "c1"}]
    _args, kwargs = client.get.call_args
    assert kwargs["headers"]["X-Tenant-ID"] == "tenant-1"
