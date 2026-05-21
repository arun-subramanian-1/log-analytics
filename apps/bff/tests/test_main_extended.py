from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, patch

import pytest

from test_main import _auth_headers, client


def test_oidc_config(client) -> None:
    with patch("app.main.facade.oidc_config", new_callable=AsyncMock) as mock_oidc:
        mock_oidc.return_value = {"enabled": False}
        resp = client.get("/api/v1/auth/oidc-config")
    assert resp.status_code == 200


def test_get_case(client) -> None:
    with patch("app.main.facade.get_case", new_callable=AsyncMock) as mock_get:
        mock_get.return_value = {"id": "c1"}
        resp = client.get("/api/v1/cases/c1", headers=_auth_headers())
    assert resp.status_code == 200


def test_upload_logs(client) -> None:
    with patch("app.main.facade.upload_logs", new_callable=AsyncMock) as mock_upload:
        mock_upload.return_value = {"batch_id": "b1"}
        resp = client.post(
            "/api/v1/cases/c1/upload",
            headers=_auth_headers(),
            files={"file": ("a.log", b"data", "text/plain")},
            data={"log_type": "raw_text"},
        )
    assert resp.status_code == 200


def test_list_devices_and_playbooks(client) -> None:
    with patch("app.main.facade.list_devices", new_callable=AsyncMock) as mock_dev:
        mock_dev.return_value = []
        assert client.get("/api/v1/devices", headers=_auth_headers()).status_code == 200
    with patch("app.main.facade.list_playbooks", new_callable=AsyncMock) as mock_pb:
        mock_pb.return_value = []
        assert client.get("/api/v1/playbooks", headers=_auth_headers()).status_code == 200


def test_invalid_token_returns_401(client) -> None:
    resp = client.get("/api/v1/cases", headers={"Authorization": "Bearer not-a-jwt"})
    assert resp.status_code == 401


def test_case_events_requires_auth(client) -> None:
    assert client.get("/api/v1/cases/c1/events").status_code == 401


def test_case_events_proxy_with_bearer_header(client) -> None:
    @asynccontextmanager
    async def mock_stream(*_args, **_kwargs):
        upstream = AsyncMock()

        async def aiter_bytes():
            yield b"data: proxied\n\n"

        upstream.aiter_bytes = aiter_bytes
        yield upstream

    with patch("httpx.AsyncClient") as cls:
        http = AsyncMock()
        cls.return_value.__aenter__.return_value = http
        http.stream = mock_stream
        resp = client.get("/api/v1/cases/c1/events", headers=_auth_headers())
    assert resp.status_code == 200
