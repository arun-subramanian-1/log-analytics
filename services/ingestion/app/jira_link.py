"""Resolve Jira link for a case — prefer stored ticket, else Connector Hub."""

from __future__ import annotations

from typing import Optional

import httpx

from portal_shared.config import Settings


async def resolve_jira_link(
    settings: Settings,
    *,
    case_id: str,
    tenant_id: str,
    product: str,
    error_id: str,
    app_version: Optional[str] = None,
    message: Optional[str] = None,
) -> tuple[Optional[str], bool, Optional[str]]:
    """
    Returns (jira_url, jira_linked, jira_error).
    jira_linked is True when a URL is known (existing or newly ensured).
    """
    async with httpx.AsyncClient(timeout=15.0) as client:
        try:
            existing = await client.get(
                f"{settings.case_management_url}/api/v1/cases/{case_id}/jira",
                headers={"X-Tenant-ID": tenant_id},
            )
            if existing.status_code == 200:
                url = existing.json().get("jira_url")
                if url:
                    return url, True, None
        except httpx.HTTPError as exc:
            return None, False, f"case_management_unreachable: {exc}"

        try:
            hub_resp = await client.post(
                f"{settings.connector_hub_url}/internal/v1/tickets/ensure",
                json={
                    "case_id": case_id,
                    "product": product,
                    "error_id": error_id,
                    "app_version": app_version,
                    "message": message,
                },
                headers={"X-Tenant-ID": tenant_id},
            )
            if hub_resp.status_code == 200:
                data = hub_resp.json()
                url = data.get("jira_url")
                if url:
                    return url, bool(data.get("linked", True)), None
                return None, False, "jira_not_configured"
            return None, False, f"connector_hub_status_{hub_resp.status_code}"
        except Exception as exc:
            return None, False, str(exc)
