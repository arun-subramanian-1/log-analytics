"""Record and list per-publish device telemetry events."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Case, Device, DeviceEvent, ErrorCaseMapping


async def resolve_hostname(
    session: AsyncSession, tenant_id: str, device_id: Optional[str], hostname: Optional[str]
) -> Optional[str]:
    if hostname:
        return hostname
    if not device_id:
        return None
    result = await session.execute(
        select(Device.hostname).where(Device.id == device_id, Device.tenant_id == tenant_id)
    )
    return result.scalar_one_or_none()


async def _resolve_event_device_id(
    session: AsyncSession, tenant_id: str, device_id: Optional[str]
) -> Optional[str]:
    """Only persist device_id when it exists in devices (FK-safe)."""
    if device_id in (None, "", "unknown-device"):
        return None
    result = await session.execute(
        select(Device.id).where(Device.id == device_id, Device.tenant_id == tenant_id)
    )
    return result.scalar_one_or_none()


async def _enrich_from_case(
    session: AsyncSession,
    tenant_id: str,
    *,
    case_id: Optional[str],
    device_id: Optional[str],
    error_id: Optional[str],
) -> tuple[Optional[str], Optional[str]]:
    if not case_id:
        return device_id, error_id
    case_row = await session.execute(
        select(Case.device_id).where(Case.id == case_id, Case.tenant_id == tenant_id)
    )
    case_device = case_row.scalar_one_or_none()
    if case_device and not device_id:
        device_id = case_device
    if not error_id:
        mapping_row = await session.execute(
            select(ErrorCaseMapping.error_id).where(
                ErrorCaseMapping.case_id == case_id, ErrorCaseMapping.tenant_id == tenant_id
            )
        )
        error_id = mapping_row.scalar_one_or_none()
    return device_id, error_id


async def record_device_event(
    session: AsyncSession,
    *,
    tenant_id: str,
    event_type: str,
    device_id: Optional[str] = None,
    hostname: Optional[str] = None,
    product: Optional[str] = None,
    error_id: Optional[str] = None,
    case_id: Optional[str] = None,
    app_version: Optional[str] = None,
) -> dict[str, Any]:
    device_id, error_id = await _enrich_from_case(
        session, tenant_id, case_id=case_id, device_id=device_id, error_id=error_id
    )
    resolved_device_id = await _resolve_event_device_id(session, tenant_id, device_id)
    resolved_hostname = await resolve_hostname(session, tenant_id, resolved_device_id, hostname)
    event_id = str(uuid.uuid4())
    session.add(
        DeviceEvent(
            id=event_id,
            tenant_id=tenant_id,
            device_id=resolved_device_id,
            hostname=resolved_hostname,
            product=product,
            error_id=error_id,
            case_id=case_id,
            event_type=event_type,
            app_version=app_version,
        )
    )
    await session.commit()
    return {
        "id": event_id,
        "device_id": resolved_device_id,
        "hostname": resolved_hostname,
        "event_type": event_type,
        "created_at": datetime.utcnow().isoformat(),
    }


async def list_device_events(
    session: AsyncSession, *, tenant_id: str, limit: int = 100
) -> list[dict[str, Any]]:
    result = await session.execute(
        select(DeviceEvent)
        .where(DeviceEvent.tenant_id == tenant_id)
        .order_by(DeviceEvent.created_at.desc())
        .limit(min(limit, 500))
    )
    events = result.scalars().all()
    return [
        {
            "id": e.id,
            "device_id": e.device_id,
            "hostname": e.hostname,
            "product": e.product,
            "error_id": e.error_id,
            "case_id": e.case_id,
            "event_type": e.event_type,
            "app_version": e.app_version,
            "created_at": e.created_at.isoformat() if e.created_at else None,
        }
        for e in events
    ]
