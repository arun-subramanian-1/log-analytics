from unittest.mock import AsyncMock, MagicMock, patch

from portal_shared.client_context import ClientContext
from portal_shared.models import Callsite, ClientErrorReport


def test_declare_client_error_server_case_id(ingestion_client) -> None:
    test_client, producer = ingestion_client
    report = ClientErrorReport(
        error_id="DB_CONN.REFUSED.V1",
        error_instance_id="inst-001",
        severity="error",
        message="Primary datastore unreachable",
        callsite=Callsite(file="data.cpp", line=10, function="connect"),
        idempotency_key="evt-001",
    )
    ctx = ClientContext(
        tenant_id="tenant-1",
        product="log-insights",
        version="1.5.0",
        commit_sha="abc123",
    )

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"case_id": "case-server-1", "created": True}
    mock_response.raise_for_status = MagicMock()

    with patch("app.main.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.__aexit__.return_value = None
        mock_client.post = AsyncMock(return_value=mock_response)
        mock_client_cls.return_value = mock_client

        with patch(
            "app.main.resolve_jira_link",
            new_callable=AsyncMock,
            return_value=(
                "https://asubramanian-personal.atlassian.net/browse/EAR-1",
                True,
                None,
            ),
        ), patch("app.main.evaluate_throttle", new_callable=AsyncMock) as mock_throttle, patch(
            "app.main.resolve_source_url",
            return_value="https://git.example.com/log-insights/blob/abc123/data.cpp#L10",
        ):
            from portal_shared.models import ThrottleDecision

            mock_throttle.return_value = ThrottleDecision(decision="collect", reason="within_cap")
            resp = test_client.post(
                "/api/v1/errors",
                json={"report": report.model_dump(), "client_context": ctx.model_dump()},
                headers={"X-Tenant-ID": "tenant-1"},
            )

    assert resp.status_code == 200
    data = resp.json()
    assert data["case_id"] == "case-server-1"
    assert data["throttle"]["decision"] == "collect"
    assert "git.example.com" in (data.get("source_url") or "")
    assert data.get("reverse_payload_url") is not None
    assert "reverse-payload-manifests" in data["reverse_payload_url"]
    assert data.get("jira_url") == "https://asubramanian-personal.atlassian.net/browse/EAR-1"
    assert data.get("jira_linked") is True
    producer.publish.assert_awaited_once()


def test_declare_client_error_missing_client_context(ingestion_client) -> None:
    test_client, _ = ingestion_client
    report = ClientErrorReport(
        error_id="E1",
        error_instance_id="i1",
        severity="error",
        message="m",
        idempotency_key="k1",
    )
    resp = test_client.post(
        "/api/v1/errors",
        json={"report": report.model_dump()},
        headers={"X-Tenant-ID": "tenant-1"},
    )
    assert resp.status_code == 400


def test_declare_client_error_tenant_mismatch(ingestion_client) -> None:
    test_client, _ = ingestion_client
    report = ClientErrorReport(
        error_id="E1",
        error_instance_id="i1",
        severity="error",
        message="m",
        idempotency_key="k1",
    )
    ctx = ClientContext(tenant_id="other-tenant", product="log-insights", version="1.0")
    resp = test_client.post(
        "/api/v1/errors",
        json={"report": report.model_dump(), "client_context": ctx.model_dump()},
        headers={"X-Tenant-ID": "tenant-1"},
    )
    assert resp.status_code == 400


def test_declare_client_error_count_only_publishes_counted_event(ingestion_client) -> None:
    test_client, producer = ingestion_client
    report = ClientErrorReport(
        error_id="E1",
        error_instance_id="i1",
        severity="error",
        message="m",
        idempotency_key="k1",
    )
    ctx = ClientContext(tenant_id="tenant-1", product="log-insights", version="1.0")

    mock_response = MagicMock()
    mock_response.json.return_value = {"case_id": "case-2", "created": False}
    mock_response.raise_for_status = MagicMock()

    with patch("app.main.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.__aexit__.return_value = None
        mock_client.post = AsyncMock(return_value=mock_response)
        mock_client_cls.return_value = mock_client

        with patch("app.main.evaluate_throttle", new_callable=AsyncMock) as mock_throttle:
            from portal_shared.models import ThrottleDecision

            mock_throttle.return_value = ThrottleDecision(
                decision="count_only", reason="cap_exceeded", retry_after_s=3600
            )
            resp = test_client.post(
                "/api/v1/errors",
                json={"report": report.model_dump(), "client_context": ctx.model_dump()},
                headers={"X-Tenant-ID": "tenant-1"},
            )

    assert resp.status_code == 200
    assert resp.json()["throttle"]["decision"] == "count_only"
    producer.publish.assert_awaited_once()
