from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.facade import PortalFacade
from portal_shared.auth import TokenClaims
from portal_shared.config import Settings

USER = TokenClaims(sub="analyst", tenant_id="tenant-1", roles=["support"])


def _mock_client(*, get_json=None, post_json=None, status=200):
    client = AsyncMock()
    client.__aenter__.return_value = client

    def _resp(payload):
        resp = MagicMock()
        resp.raise_for_status = MagicMock()
        resp.status_code = status
        resp.json.return_value = payload
        resp.text = "null" if payload is None else ""
        return resp

    client.get.return_value = _resp(get_json)
    client.post.return_value = _resp(post_json if post_json is not None else get_json)
    return client


@pytest.mark.asyncio
async def test_facade_oidc_config() -> None:
    facade = PortalFacade(Settings())
    client = _mock_client(get_json={"enabled": False})
    with patch("app.facade.httpx.AsyncClient", return_value=client):
        cfg = await facade.oidc_config()
    assert cfg["enabled"] is False


@pytest.mark.asyncio
async def test_facade_create_case() -> None:
    facade = PortalFacade(Settings())
    client = _mock_client(post_json={"id": "c1", "title": "VPN"})
    with patch("app.facade.httpx.AsyncClient", return_value=client):
        case = await facade.create_case(USER, "VPN issue", "1.0.0")
    assert case["id"] == "c1"


@pytest.mark.asyncio
async def test_facade_get_case_merges_collections() -> None:
    facade = PortalFacade(Settings())
    client = AsyncMock()
    client.__aenter__.return_value = client
    detail_resp = MagicMock()
    detail_resp.status_code = 200
    detail_resp.json.return_value = {
        "case": {"id": "c1", "title": "T", "status": "open"},
        "error_id": "E1",
        "log_batches": [],
        "resolutions": [],
    }
    coll_resp = MagicMock()
    coll_resp.status_code = 200
    coll_resp.json.return_value = [{"id": "req-1"}]
    client.get.side_effect = [detail_resp, coll_resp]
    with (
        patch("app.facade.httpx.AsyncClient", return_value=client),
        patch(
            "app.facade.query_case_timeline",
            return_value={"events": [{"event_id": "e1"}], "correlation_summary": []},
        ),
    ):
        data = await facade.get_case(USER, "c1")
    assert data["collection_requests"] == [{"id": "req-1"}]
    assert data["timeline"] == [{"event_id": "e1"}]


@pytest.mark.asyncio
async def test_facade_upload_logs() -> None:
    facade = PortalFacade(Settings())
    client = _mock_client(post_json={"batch_id": "b1"})
    with patch("app.facade.httpx.AsyncClient", return_value=client):
        result = await facade.upload_logs(USER, "c1", "app.log", b"log", "text/plain", "raw_text")
    assert result["batch_id"] == "b1"


@pytest.mark.asyncio
async def test_facade_list_devices_and_playbooks() -> None:
    facade = PortalFacade(Settings())
    client = AsyncMock()
    client.__aenter__.return_value = client
    dev_resp = MagicMock()
    dev_resp.raise_for_status = MagicMock()
    dev_resp.json.return_value = [{"id": "d1"}]
    pb_resp = MagicMock()
    pb_resp.raise_for_status = MagicMock()
    pb_resp.json.return_value = [{"playbook_id": "pb1"}]
    client.get.side_effect = [dev_resp, pb_resp]
    with patch("app.facade.httpx.AsyncClient", return_value=client):
        devices = await facade.list_devices(USER)
        playbooks = await facade.list_playbooks()
    assert devices[0]["id"] == "d1"
    assert playbooks[0]["playbook_id"] == "pb1"


@pytest.mark.asyncio
async def test_facade_diagnose_and_ask() -> None:
    facade = PortalFacade(Settings())
    client = AsyncMock()
    client.__aenter__.return_value = client
    diag_resp = MagicMock()
    diag_resp.raise_for_status = MagicMock()
    diag_resp.json.return_value = {"case_id": "c1", "hypotheses": []}
    ask_resp = MagicMock()
    ask_resp.raise_for_status = MagicMock()
    ask_resp.json.return_value = {"answer": "Check auth", "case_id": "c1"}
    client.post.side_effect = [diag_resp, ask_resp]
    with patch("app.facade.httpx.AsyncClient", return_value=client):
        diag = await facade.diagnose(USER, "c1", "AUTH_TIMEOUT", "Auth")
        ask = await facade.ask_agent(USER, "c1", "What failed?", "AUTH_TIMEOUT", "Auth")
    assert diag["case_id"] == "c1"
    assert ask["case_id"] == "c1"


def test_notification_sse_url() -> None:
    facade = PortalFacade(Settings())
    url = facade.notification_sse_url("case-1", "tenant-1")
    assert "case-1" in url
    assert "tenant_id=tenant-1" in url
