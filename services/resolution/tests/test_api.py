from unittest.mock import AsyncMock, patch

import pytest
from fastapi.testclient import TestClient

from portal_shared.models import Playbook, PlaybookStep


@pytest.mark.asyncio
async def test_resolve_endpoint() -> None:
    playbook = Playbook(
        playbook_id="pb1",
        title="Auth timeout",
        root_cause="Token expired",
        steps=[PlaybookStep(order=1, title="Refresh", description="Re-login")],
    )
    with patch(
        "app.api._match_playbook",
        new_callable=AsyncMock,
        return_value=(playbook, 0.92, "rule"),
    ):
        from app.api import app

        with TestClient(app) as client:
            resp = client.get(
                "/api/v1/resolve",
                params={
                    "case_id": "c1",
                    "error_code": "AUTH_TIMEOUT",
                    "module": "AuthService",
                },
            )
    assert resp.status_code == 200
    assert resp.json()["confidence"] == 0.92


def test_health_and_resolve_without_match() -> None:
    with patch("app.api._match_playbook", new_callable=AsyncMock, return_value=(None, 0.0, "none")):
        from app.api import app

        with TestClient(app) as client:
            assert client.get("/health").json()["service"] == "resolution"
            resp = client.get("/api/v1/resolve", params={"case_id": "c1"})
    assert resp.status_code == 200
    assert resp.json()["playbook"] is None
