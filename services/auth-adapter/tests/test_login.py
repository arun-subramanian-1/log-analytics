from fastapi.testclient import TestClient

from app.main import app


def test_login_assigns_roles_by_username() -> None:
    with TestClient(app) as client:
        admin = client.post(
            "/api/v1/auth/login",
            json={"username": "admin", "password": "x", "tenant_id": "t1"},
        )
        customer = client.post(
            "/api/v1/auth/login",
            json={"username": "customer", "password": "x", "tenant_id": "t1"},
        )
    assert admin.status_code == 200
    assert "kb_admin" in admin.json()["roles"]
    assert customer.json()["roles"] == ["customer"]


def test_oidc_config_reflects_settings() -> None:
    with TestClient(app) as client:
        resp = client.get("/api/v1/auth/oidc-config")
    assert resp.status_code == 200
    assert "enabled" in resp.json()
