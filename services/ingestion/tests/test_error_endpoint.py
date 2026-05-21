"""POST /api/v1/errors response contract."""

from unittest.mock import AsyncMock, MagicMock, patch

from portal_shared.client_context import ClientContext
from portal_shared.models import ClientErrorReport, ThrottleDecision


def test_error_endpoint_returns_case_id_and_throttle(ingestion_client) -> None:
    test_client, _producer = ingestion_client
    report = ClientErrorReport(error_id="E.TEST.V1", message="m", idempotency_key="k1")
    ctx = ClientContext(tenant_id="tenant-1", product="p", version="1.0.0")

    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {"case_id": "case-x", "created": False}
    mock_response.raise_for_status = MagicMock()

    with patch("app.main.httpx.AsyncClient") as mock_client_cls:
        mock_client = AsyncMock()
        mock_client.__aenter__.return_value = mock_client
        mock_client.__aexit__.return_value = None
        mock_client.post = AsyncMock(return_value=mock_response)
        mock_client_cls.return_value = mock_client

        with patch("app.main.evaluate_throttle", new_callable=AsyncMock) as mock_throttle:
            mock_throttle.return_value = ThrottleDecision(decision="count_only", reason="cap")
            resp = test_client.post(
                "/api/v1/errors",
                json={"report": report.model_dump(), "client_context": ctx.model_dump()},
                headers={"X-Tenant-ID": "tenant-1"},
            )

    assert resp.status_code == 200
    body = resp.json()
    assert body["case_id"] == "case-x"
    assert body["throttle"]["decision"] == "count_only"
