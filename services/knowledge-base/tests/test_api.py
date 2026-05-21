import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client():
    from app.main import app

    with TestClient(app) as c:
        yield c


def test_list_playbooks(client) -> None:
    resp = client.get("/api/v1/playbooks")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data) >= 1
    assert "playbook_id" in data[0]


def test_match_playbook_by_error_code(client) -> None:
    resp = client.get(
        "/api/v1/playbooks/match",
        params={"error_code": "AUTH_TIMEOUT", "module": "AuthService"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body is None or body.get("playbook_id")


def test_evidence_templates_for_known_error(client) -> None:
    resp = client.get("/api/v1/evidence-templates", params={"error_code": "AUTH_TIMEOUT"})
    assert resp.status_code == 200
    assert len(resp.json()) >= 1


def test_resolve_source_map(client) -> None:
    resp = client.get(
        "/api/v1/source-maps/resolve",
        params={"error_code": "AUTH_TIMEOUT", "module": "AuthService"},
    )
    assert resp.status_code == 200
    assert resp.json()["source_file"] == "TokenValidator.java"


def test_resolve_source_map_not_found(client) -> None:
    resp = client.get("/api/v1/source-maps/resolve", params={"error_code": "UNKNOWN"})
    assert resp.status_code == 404
