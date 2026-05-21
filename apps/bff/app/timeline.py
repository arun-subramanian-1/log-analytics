"""Query OpenSearch for normalized log events indexed by the correlation worker."""

from __future__ import annotations

from typing import Any

from opensearchpy import OpenSearch

from portal_shared.config import Settings


def _client(settings: Settings) -> OpenSearch:
    return OpenSearch(
        hosts=[settings.opensearch_url],
        use_ssl=settings.opensearch_url.startswith("https"),
        verify_certs=False,
    )


def _index_name(settings: Settings, tenant_id: str) -> str:
    return f"{settings.opensearch_index_prefix}-{tenant_id}"


def _build_correlation_summary(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Aggregate error_code / module pairs from indexed events (POC)."""
    buckets: dict[str, dict[str, Any]] = {}
    for ev in events:
        code = ev.get("error_code") or "UNKNOWN"
        module = ev.get("module") or ""
        key = f"{code}:{module}"
        if key not in buckets:
            buckets[key] = {
                "error_code": code if ev.get("error_code") else None,
                "module": module or None,
                "event_count": 0,
                "sample_message": ev.get("message", "")[:200],
            }
        buckets[key]["event_count"] += 1
    return sorted(buckets.values(), key=lambda x: -x["event_count"])


def query_case_timeline(
    settings: Settings,
    *,
    tenant_id: str,
    case_id: str,
    limit: int = 100,
) -> dict[str, Any]:
    """Return parsed log events and a lightweight correlation summary for the UI."""
    client = _client(settings)
    index = _index_name(settings, tenant_id)
    try:
        if not client.indices.exists(index=index):
            return {"events": [], "correlation_summary": []}
        resp = client.search(
            index=index,
            body={
                "query": {"term": {"case_id": case_id}},
                "sort": [{"timestamp": {"order": "desc"}}],
                "size": limit,
            },
        )
        events = [hit["_source"] for hit in resp.get("hits", {}).get("hits", [])]
    except Exception:
        return {"events": [], "correlation_summary": []}

    return {
        "events": events,
        "correlation_summary": _build_correlation_summary(events),
    }
