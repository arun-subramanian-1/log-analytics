"""Server-side case_id resolution for Lane A uploads."""

from __future__ import annotations

import httpx

from portal_shared.config import Settings


async def resolve_case_id_for_error(
    settings: Settings,
    *,
    tenant_id: str,
    product: str,
    error_id: str,
    app_version: str | None = None,
) -> str:
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{settings.case_management_url}/api/v1/cases/find-or-create-for-error",
            json={
                "product": product,
                "error_id": error_id,
                "app_version": app_version,
            },
            headers={"X-Tenant-ID": tenant_id},
        )
        resp.raise_for_status()
        return resp.json()["case_id"]
