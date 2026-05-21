"""Connector Hub — Jira Cloud POC (create + track, no webhooks)."""

from __future__ import annotations

from typing import Optional

import httpx
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

from app.adapters.jira import JiraConfig, ensure_jira_issue
from portal_shared.config import get_settings
from portal_shared.observability import instrument_fastapi, setup_observability

settings = get_settings()
setup_observability(settings)
app = FastAPI(title="Connector Hub", version="0.1.0")
instrument_fastapi(app, settings)


class EnsureTicketRequest(BaseModel):
    case_id: str
    product: str
    error_id: str
    app_version: Optional[str] = None
    message: Optional[str] = None


class EnsureTicketResponse(BaseModel):
    jira_key: Optional[str] = None
    jira_url: Optional[str] = None
    created: bool = False
    linked: bool = False


async def _get_stored_jira(case_id: str, tenant_id: str) -> Optional[dict]:
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(
            f"{settings.case_management_url}/api/v1/cases/{case_id}/jira",
            headers={"X-Tenant-ID": tenant_id},
        )
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.json()


async def _register_jira(
    *,
    case_id: str,
    tenant_id: str,
    product: str,
    error_id: str,
    jira_key: str,
    jira_url: str,
    idempotency_key: str,
) -> None:
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(
            f"{settings.case_management_url}/internal/v1/cases/{case_id}/external-tickets",
            json={
                "provider": "jira",
                "external_key": jira_key,
                "external_url": jira_url,
                "product": product,
                "error_id": error_id,
                "idempotency_key": idempotency_key,
            },
            headers={"X-Tenant-ID": tenant_id},
        )
        resp.raise_for_status()


@app.get("/health")
async def health() -> dict[str, str]:
    configured = JiraConfig.from_env() is not None
    return {"status": "ok", "service": "connector-hub", "jira_configured": str(configured).lower()}


@app.post("/internal/v1/tickets/ensure", response_model=EnsureTicketResponse)
async def ensure_ticket(
    body: EnsureTicketRequest,
    x_tenant_id: str = Header(..., alias="X-Tenant-ID"),
) -> EnsureTicketResponse:
    """
    Idempotent Jira issue for a portal case.

    Uses Jira labels (tenant + product + error_id) so duplicate tickets are not created.
    """
    from app.jira_labels import idempotency_key as make_idem_key

    stored = await _get_stored_jira(body.case_id, x_tenant_id)
    if stored:
        return EnsureTicketResponse(
            jira_key=stored["jira_key"],
            jira_url=stored["jira_url"],
            created=False,
            linked=True,
        )

    ref = await ensure_jira_issue(
        tenant_id=x_tenant_id,
        case_id=body.case_id,
        product=body.product,
        error_id=body.error_id,
        app_version=body.app_version,
        message=body.message,
    )
    if ref is None:
        return EnsureTicketResponse(linked=False)

    idem = make_idem_key(
        tenant_id=x_tenant_id,
        case_id=body.case_id,
        product=body.product,
        error_id=body.error_id,
    )
    await _register_jira(
        case_id=body.case_id,
        tenant_id=x_tenant_id,
        product=body.product,
        error_id=body.error_id,
        jira_key=ref.key,
        jira_url=ref.url,
        idempotency_key=idem,
    )
    return EnsureTicketResponse(
        jira_key=ref.key,
        jira_url=ref.url,
        created=ref.created,
        linked=True,
    )
