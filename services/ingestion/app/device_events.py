"""Best-effort device event recording in case-management."""

from __future__ import annotations

import logging
from typing import Optional

import httpx

from portal_shared.config import Settings

logger = logging.getLogger(__name__)


async def record_device_event(
    settings: Settings,
    *,
    tenant_id: str,
    event_type: str,
    device_id: Optional[str] = None,
    hostname: Optional[str] = None,
    product: Optional[str] = None,
    error_id: Optional[str] = None,
    case_id: Optional[str] = None,
    app_version: Optional[str] = None,
) -> None:
    payload = {
        "event_type": event_type,
        "device_id": device_id,
        "hostname": hostname,
        "product": product,
        "error_id": error_id,
        "case_id": case_id,
        "app_version": app_version,
    }
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.post(
                f"{settings.case_management_url}/api/v1/device-events",
                json=payload,
                headers={"X-Tenant-ID": tenant_id},
            )
            resp.raise_for_status()
    except httpx.HTTPError as exc:
        logger.warning(
            "device event not recorded (%s): %s case_id=%s error_id=%s",
            event_type,
            exc,
            case_id,
            error_id,
        )
