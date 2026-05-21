from fastapi.testclient import TestClient

from portal_shared.auth import TokenClaims, create_access_token
from portal_shared.config import get_settings

from app.main import app


def test_validate_token_returns_claims() -> None:
    settings = get_settings()
    token = create_access_token(
        settings, TokenClaims(sub="support", tenant_id="t1", roles=["support"])
    )
    with TestClient(app) as client:
        resp = client.post(
            "/api/v1/auth/validate",
            headers={"authorization": f"Bearer {token}"},
        )
    assert resp.status_code == 200
    assert resp.json()["sub"] == "support"
    assert resp.json()["tenant_id"] == "t1"


def test_validate_rejects_bad_header() -> None:
    with TestClient(app) as client:
        resp = client.post("/api/v1/auth/validate", headers={"authorization": "Basic x"})
    assert resp.status_code == 401
