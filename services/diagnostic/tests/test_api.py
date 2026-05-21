from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from portal_shared.models import CollectionManifest, DiagnosticResult, EvidenceItem, EvidenceType, Hypothesis


@pytest.fixture
def client():
    from app.main import app

    with TestClient(app) as c:
        yield c


def test_health_includes_llm_provider(client) -> None:
    resp = client.get("/health")
    assert resp.status_code == 200
    assert "llm_provider" in resp.json()


def test_agent_workflow(client) -> None:
    diagnostic = DiagnosticResult(
        case_id="c1",
        hypotheses=[Hypothesis(id="h1", summary="Auth timeout", confidence=0.8)],
        manifest=CollectionManifest(
            request_id="req-1",
            case_id="c1",
            tenant_id="t1",
            device_id="dev-1",
            customer_message="Please retry login",
            items=[
                EvidenceItem(
                    type=EvidenceType.LOG,
                    channel="Application",
                    provider="AuthService",
                    hours=24,
                    reason="Capture auth traces",
                )
            ],
        ),
    )
    workflow_result = MagicMock()
    workflow_result.diagnostic = diagnostic

    with patch("app.main.DiagnosticAgentOrchestrator") as orch_cls:
        instance = orch_cls.return_value
        instance.run = AsyncMock(return_value=workflow_result)
        instance.apply_side_effects = AsyncMock()
        instance.publish_completed = AsyncMock()
        resp = client.post(
            "/api/v1/agent/workflow",
            json={
                "case_id": "c1",
                "tenant_id": "t1",
                "error_code": "AUTH_TIMEOUT",
                "module": "AuthService",
            },
        )
    assert resp.status_code == 200
    assert resp.json()["case_id"] == "c1"


def test_ask_analyst_copilot(client) -> None:
    step = MagicMock()
    step.success = True
    step.message = "ok"
    step.output = {"answer": "Check identity provider latency."}
    triage = MagicMock()
    triage.run = AsyncMock(return_value=step)
    with (
        patch("app.main.TriageAgent", return_value=triage),
        patch("app.main.AnalystCopilotAgent") as agent_cls,
    ):
        agent_cls.return_value.run = AsyncMock(return_value=step)
        resp = client.post(
            "/api/v1/agent/ask",
            json={
                "question": "What should I check first?",
                "case_id": "c1",
                "tenant_id": "t1",
                "error_code": "AUTH_TIMEOUT",
            },
        )
    assert resp.status_code == 200
    assert "identity provider" in resp.json()["answer"].lower()


def test_diagnose_delegates_to_workflow(client) -> None:
    diagnostic = DiagnosticResult(
        case_id="c1",
        hypotheses=[],
        manifest=CollectionManifest(
            request_id="r1",
            case_id="c1",
            tenant_id="t1",
            device_id="d1",
            customer_message="ok",
            items=[],
        ),
    )
    workflow_result = MagicMock()
    workflow_result.diagnostic = diagnostic
    with patch("app.main.DiagnosticAgentOrchestrator") as orch_cls:
        instance = orch_cls.return_value
        instance.run = AsyncMock(return_value=workflow_result)
        instance.apply_side_effects = AsyncMock()
        instance.publish_completed = AsyncMock()
        resp = client.post(
            "/api/v1/diagnose",
            params={"case_id": "c1", "tenant_id": "t1", "error_code": "E1"},
        )
    assert resp.status_code == 200


def test_workflow_raises_without_diagnostic(client) -> None:
    workflow_result = MagicMock()
    workflow_result.diagnostic = None
    with patch("app.main.DiagnosticAgentOrchestrator") as orch_cls:
        instance = orch_cls.return_value
        instance.run = AsyncMock(return_value=workflow_result)
        instance.apply_side_effects = AsyncMock()
        instance.publish_completed = AsyncMock()
        with pytest.raises(ValueError):
            client.post(
                "/api/v1/agent/workflow",
                json={"case_id": "c1", "tenant_id": "t1"},
            )
