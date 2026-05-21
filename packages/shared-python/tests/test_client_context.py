import json

from portal_shared.client_context import ClientContext, parse_client_context_header


def test_parse_client_context_header_valid_json() -> None:
    raw = json.dumps(
        {
            "product": "enterprise-workspace",
            "version": "1.4.2+4821",
            "sku": "EWS",
        }
    )
    ctx = parse_client_context_header(raw, "fallback-tenant")
    assert ctx is not None
    assert ctx.product == "enterprise-workspace"
    assert ctx.tenant_id == "fallback-tenant"


def test_parse_client_context_header_invalid_returns_none() -> None:
    assert parse_client_context_header("not-json", "t1") is None
    assert parse_client_context_header(None, "t1") is None


def test_client_context_model() -> None:
    ctx = ClientContext(tenant_id="t1", product="log-insights", version="2.0.0")
    assert ctx.layout is None
    assert ctx.extra == {}
