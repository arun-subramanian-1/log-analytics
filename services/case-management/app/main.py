import logging
import uuid
from datetime import datetime
from typing import Any, Optional

logger = logging.getLogger(__name__)

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.device_events import list_device_events, record_device_event
from app.db.models import (
    AuditLog,
    Case,
    CollectionRequest,
    Device,
    ErrorCaseMapping,
    ExternalTicket,
    LogBatch,
    Resolution,
    Tenant,
)
from app.repositories import CaseRepository
from app.db.session import SessionLocal, get_db
from portal_shared.config import get_settings
from portal_shared.events import AuditEvent
from portal_shared.models import CaseStatus, CollectionRequestStatus
from portal_shared.observability import instrument_fastapi, setup_observability

settings = get_settings()
setup_observability(settings)
app = FastAPI(title="Case Management Service", version="0.1.0")
instrument_fastapi(app, settings)


class FindOrCreateForErrorRequest(BaseModel):
    product: str
    error_id: str
    app_version: Optional[str] = None


class FindOrCreateForErrorResponse(BaseModel):
    case_id: str
    created: bool


class JiraLinkResponse(BaseModel):
    jira_key: str
    jira_url: str
    case_id: str


class RegisterExternalTicketRequest(BaseModel):
    provider: str = "jira"
    external_key: str
    external_url: str
    product: str
    error_id: str
    idempotency_key: Optional[str] = None


class CreateCaseRequest(BaseModel):
    title: str
    device_id: Optional[str] = None
    app_version: Optional[str] = None
    priority: int = 3


class CaseResponse(BaseModel):
    id: str
    tenant_id: str
    title: Optional[str]
    status: str
    device_id: Optional[str]
    app_version: Optional[str]
    created_at: datetime
    updated_at: datetime


class CreateDeviceRequest(BaseModel):
    """device_id is the installer-generated UUID (portal-collector-profile.json)."""
    device_id: Optional[str] = None
    hostname: str
    os: str
    os_version: str
    agent_version: str
    app_version: Optional[str] = None


class RegisterDeviceResponse(BaseModel):
    device_id: str
    created: bool


class CreateDeviceEventRequest(BaseModel):
    event_type: str
    device_id: Optional[str] = None
    hostname: Optional[str] = None
    product: Optional[str] = None
    error_id: Optional[str] = None
    case_id: Optional[str] = None
    app_version: Optional[str] = None


async def db_with_tenant(x_tenant_id: str = Header(..., alias="X-Tenant-ID")) -> AsyncSession:
    async for session in get_db(x_tenant_id):
        yield session


async def ensure_tenant(session: AsyncSession, tenant_id: str) -> None:
    result = await session.execute(select(Tenant).where(Tenant.id == tenant_id))
    if not result.scalar_one_or_none():
        session.add(Tenant(id=tenant_id, name=f"Tenant {tenant_id}"))
        await session.commit()


async def audit(
    session: AsyncSession,
    tenant_id: str,
    user_id: Optional[str],
    action: str,
    resource_type: str,
    resource_id: str,
    metadata: dict[str, Any] | None = None,
) -> None:
    session.add(
        AuditLog(
            id=str(uuid.uuid4()),
            tenant_id=tenant_id,
            user_id=user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            audit_metadata=metadata or {},
        )
    )


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "case-management"}


@app.post("/api/v1/cases/find-or-create-for-error", response_model=FindOrCreateForErrorResponse)
async def find_or_create_for_error(
    body: FindOrCreateForErrorRequest,
    session: AsyncSession = Depends(db_with_tenant),
    x_tenant_id: str = Header(..., alias="X-Tenant-ID"),
) -> FindOrCreateForErrorResponse:
    await ensure_tenant(session, x_tenant_id)
    repo = CaseRepository(session, x_tenant_id)
    case, created = await repo.find_or_create_for_error(
        product=body.product,
        error_id=body.error_id,
        app_version=body.app_version,
    )
    await session.commit()
    return FindOrCreateForErrorResponse(case_id=case.id, created=created)


@app.post("/api/v1/cases", response_model=CaseResponse)
async def create_case(
    body: CreateCaseRequest,
    session: AsyncSession = Depends(db_with_tenant),
    x_tenant_id: str = Header(..., alias="X-Tenant-ID"),
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
) -> CaseResponse:
    await ensure_tenant(session, x_tenant_id)
    repo = CaseRepository(session, x_tenant_id)
    case = await repo.create(
        title=body.title,
        device_id=body.device_id,
        app_version=body.app_version,
        priority=body.priority,
    )
    await audit(session, x_tenant_id, x_user_id, "create", "case", case.id)
    await session.commit()
    await session.refresh(case)
    return CaseResponse(
        id=case.id,
        tenant_id=case.tenant_id,
        title=case.title,
        status=case.status,
        device_id=case.device_id,
        app_version=case.app_version,
        created_at=case.created_at,
        updated_at=case.updated_at,
    )


@app.get("/api/v1/cases", response_model=list[CaseResponse])
async def list_cases(
    session: AsyncSession = Depends(db_with_tenant),
    x_tenant_id: str = Header(..., alias="X-Tenant-ID"),
    status: Optional[str] = Query(None),
    product: Optional[str] = Query(None),
    error_id: Optional[str] = Query(None),
    limit: int = Query(50, le=200),
) -> list[CaseResponse]:
    repo = CaseRepository(session, x_tenant_id)
    cases = await repo.list(status=status, product=product, error_id=error_id, limit=limit)
    return [
        CaseResponse(
            id=c.id,
            tenant_id=c.tenant_id,
            title=c.title,
            status=c.status,
            device_id=c.device_id,
            app_version=c.app_version,
            created_at=c.created_at,
            updated_at=c.updated_at,
        )
        for c in cases
    ]


@app.get("/api/v1/cases/{case_id}/jira", response_model=JiraLinkResponse)
async def get_case_jira_link(
    case_id: str,
    session: AsyncSession = Depends(db_with_tenant),
    x_tenant_id: str = Header(..., alias="X-Tenant-ID"),
) -> JiraLinkResponse:
    result = await session.execute(
        select(ExternalTicket).where(
            ExternalTicket.case_id == case_id,
            ExternalTicket.tenant_id == x_tenant_id,
            ExternalTicket.provider == "jira",
        )
    )
    row = result.scalar_one_or_none()
    if not row:
        raise HTTPException(404, "No Jira ticket linked for this case")
    return JiraLinkResponse(jira_key=row.external_key, jira_url=row.external_url, case_id=case_id)


@app.post("/internal/v1/cases/{case_id}/external-tickets", response_model=JiraLinkResponse)
async def register_external_ticket(
    case_id: str,
    body: RegisterExternalTicketRequest,
    session: AsyncSession = Depends(db_with_tenant),
    x_tenant_id: str = Header(..., alias="X-Tenant-ID"),
) -> JiraLinkResponse:
    """Idempotent register — same case_id + provider returns existing link."""
    await ensure_tenant(session, x_tenant_id)
    result = await session.execute(
        select(ExternalTicket).where(
            ExternalTicket.case_id == case_id,
            ExternalTicket.provider == body.provider,
        )
    )
    existing = result.scalar_one_or_none()
    if existing:
        return JiraLinkResponse(
            jira_key=existing.external_key,
            jira_url=existing.external_url,
            case_id=case_id,
        )
    session.add(
        ExternalTicket(
            id=str(uuid.uuid4()),
            tenant_id=x_tenant_id,
            case_id=case_id,
            provider=body.provider,
            external_key=body.external_key,
            external_url=body.external_url,
            product=body.product,
            error_id=body.error_id,
            idempotency_key=body.idempotency_key,
        )
    )
    await session.commit()
    return JiraLinkResponse(
        jira_key=body.external_key,
        jira_url=body.external_url,
        case_id=case_id,
    )


@app.get("/api/v1/cases/{case_id}/detail")
async def get_case_detail(
    case_id: str,
    session: AsyncSession = Depends(db_with_tenant),
    x_tenant_id: str = Header(..., alias="X-Tenant-ID"),
) -> dict[str, Any]:
    """Aggregated case view for BFF / triage: error mapping, Jira, batches, resolutions."""
    case_result = await session.execute(select(Case).where(Case.id == case_id))
    case = case_result.scalar_one_or_none()
    if not case:
        raise HTTPException(404, "Case not found")

    mapping_result = await session.execute(
        select(ErrorCaseMapping).where(
            ErrorCaseMapping.case_id == case_id,
            ErrorCaseMapping.tenant_id == x_tenant_id,
        )
    )
    mapping = mapping_result.scalar_one_or_none()

    jira_result = await session.execute(
        select(ExternalTicket).where(
            ExternalTicket.case_id == case_id,
            ExternalTicket.provider == "jira",
        )
    )
    jira_row = jira_result.scalar_one_or_none()

    batches_result = await session.execute(
        select(LogBatch).where(LogBatch.case_id == case_id).order_by(LogBatch.created_at.desc())
    )
    batches = batches_result.scalars().all()

    resolutions_result = await session.execute(
        select(Resolution).where(Resolution.case_id == case_id).order_by(Resolution.applied_at.desc())
    )
    resolutions = resolutions_result.scalars().all()

    return {
        "case": {
            "id": case.id,
            "tenant_id": case.tenant_id,
            "title": case.title,
            "status": case.status,
            "device_id": case.device_id,
            "app_version": case.app_version,
            "created_at": case.created_at.isoformat(),
            "updated_at": case.updated_at.isoformat(),
        },
        "error_id": mapping.error_id if mapping else None,
        "product": mapping.product if mapping else None,
        "jira": (
            {"jira_key": jira_row.external_key, "jira_url": jira_row.external_url}
            if jira_row
            else None
        ),
        "log_batches": [
            {
                "batch_id": b.id,
                "s3_uri": b.s3_uri,
                "checksum": b.checksum,
                "log_types": b.log_types,
                "parsed_status": b.parsed_status,
                "created_at": b.created_at.isoformat() if b.created_at else None,
            }
            for b in batches
        ],
        "resolutions": [
            {
                "resolution_id": r.id,
                "playbook_id": r.playbook_id,
                "confidence": r.confidence,
                "tier": r.tier,
                "signature_hash": r.signature_hash,
                "applied_at": r.applied_at.isoformat() if r.applied_at else None,
            }
            for r in resolutions
        ],
    }


@app.get("/api/v1/cases/{case_id}/error-context")
async def get_case_error_context(
    case_id: str,
    session: AsyncSession = Depends(db_with_tenant),
    x_tenant_id: str = Header(..., alias="X-Tenant-ID"),
) -> dict[str, Any]:
    """Minimal context for Connector Hub / resolution worker."""
    mapping_result = await session.execute(
        select(ErrorCaseMapping).where(
            ErrorCaseMapping.case_id == case_id,
            ErrorCaseMapping.tenant_id == x_tenant_id,
        )
    )
    mapping = mapping_result.scalar_one_or_none()
    if not mapping:
        raise HTTPException(404, "No error mapping for case")
    return {
        "case_id": case_id,
        "product": mapping.product,
        "error_id": mapping.error_id,
    }


@app.get("/api/v1/cases/{case_id}", response_model=CaseResponse)
async def get_case(case_id: str, session: AsyncSession = Depends(db_with_tenant)) -> CaseResponse:
    result = await session.execute(select(Case).where(Case.id == case_id))
    case = result.scalar_one_or_none()
    if not case:
        raise HTTPException(404, "Case not found")
    return CaseResponse(
        id=case.id,
        tenant_id=case.tenant_id,
        title=case.title,
        status=case.status,
        device_id=case.device_id,
        app_version=case.app_version,
        created_at=case.created_at,
        updated_at=case.updated_at,
    )


@app.patch("/api/v1/cases/{case_id}/status")
async def update_case_status(
    case_id: str,
    status: str,
    session: AsyncSession = Depends(db_with_tenant),
    x_tenant_id: str = Header(..., alias="X-Tenant-ID"),
) -> dict[str, str]:
    result = await session.execute(select(Case).where(Case.id == case_id))
    case = result.scalar_one_or_none()
    if not case:
        raise HTTPException(404, "Case not found")
    case.status = status
    case.updated_at = datetime.utcnow()
    await session.commit()
    return {"case_id": case_id, "status": status}


async def _lookup_device_by_id(
    session: AsyncSession, tenant_id: str, device_id: str
) -> Optional[Device]:
    result = await session.execute(
        select(Device).where(Device.tenant_id == tenant_id, Device.id == device_id)
    )
    return result.scalar_one_or_none()


async def _safe_record_device_event(session: AsyncSession, **kwargs: Any) -> None:
    try:
        await record_device_event(session, **kwargs)
    except Exception:
        logger.exception(
            "device_events record failed (non-fatal): %s", kwargs.get("event_type")
        )


@app.post("/api/v1/devices", response_model=RegisterDeviceResponse)
async def register_device(
    body: CreateDeviceRequest,
    session: AsyncSession = Depends(db_with_tenant),
    x_tenant_id: str = Header(..., alias="X-Tenant-ID"),
    x_user_id: Optional[str] = Header(None, alias="X-User-ID"),
) -> RegisterDeviceResponse:
    """Register or refresh by installer device_id (same hostname may map to many devices)."""
    await ensure_tenant(session, x_tenant_id)
    device_id = (body.device_id or "").strip() or str(uuid.uuid4())
    existing = await _lookup_device_by_id(session, x_tenant_id, device_id)
    now = datetime.utcnow()
    if existing:
        existing.hostname = body.hostname
        existing.os = body.os
        existing.os_version = body.os_version
        existing.agent_version = body.agent_version
        existing.app_version = body.app_version
        existing.last_seen_at = now
        await audit(
            session,
            x_tenant_id,
            x_user_id,
            "device_refresh",
            "device",
            existing.id,
            {"hostname": body.hostname},
        )
        await session.commit()
        await _safe_record_device_event(
            session,
            tenant_id=x_tenant_id,
            event_type="device_refreshed",
            device_id=existing.id,
            hostname=body.hostname,
            app_version=body.app_version,
        )
        return RegisterDeviceResponse(device_id=device_id, created=False)

    session.add(
        Device(
            id=device_id,
            tenant_id=x_tenant_id,
            hostname=body.hostname,
            os=body.os,
            os_version=body.os_version,
            agent_version=body.agent_version,
            app_version=body.app_version,
            last_seen_at=now,
        )
    )
    await audit(
        session,
        x_tenant_id,
        x_user_id,
        "device_register",
        "device",
        device_id,
        {"hostname": body.hostname, "os": body.os},
    )
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        existing = await _lookup_device_by_id(session, x_tenant_id, device_id)
        if not existing:
            raise
        existing.hostname = body.hostname
        existing.os = body.os
        existing.os_version = body.os_version
        existing.agent_version = body.agent_version
        existing.app_version = body.app_version
        existing.last_seen_at = now
        await session.commit()
        await _safe_record_device_event(
            session,
            tenant_id=x_tenant_id,
            event_type="device_refreshed",
            device_id=existing.id,
            hostname=body.hostname,
            app_version=body.app_version,
        )
        return RegisterDeviceResponse(device_id=existing.id, created=False)

    await _safe_record_device_event(
        session,
        tenant_id=x_tenant_id,
        event_type="device_registered",
        device_id=device_id,
        hostname=body.hostname,
        app_version=body.app_version,
    )
    return RegisterDeviceResponse(device_id=device_id, created=True)


@app.post("/api/v1/devices/{device_id}/heartbeat")
async def device_heartbeat(
    device_id: str,
    session: AsyncSession = Depends(db_with_tenant),
    x_tenant_id: str = Header(..., alias="X-Tenant-ID"),
) -> dict[str, Any]:
    result = await session.execute(
        select(Device).where(Device.id == device_id, Device.tenant_id == x_tenant_id)
    )
    device = result.scalar_one_or_none()
    if not device:
        raise HTTPException(404, "Device not found")
    device.last_seen_at = datetime.utcnow()
    await session.commit()
    return {"device_id": device_id, "last_seen_at": device.last_seen_at.isoformat()}


@app.get("/api/v1/devices")
async def list_devices(session: AsyncSession = Depends(db_with_tenant)) -> list[dict]:
    result = await session.execute(select(Device).order_by(Device.last_seen_at.desc().nulls_last()))
    devices = result.scalars().all()
    return [
        {
            "id": d.id,
            "hostname": d.hostname,
            "os": d.os,
            "agent_version": d.agent_version,
            "last_seen_at": d.last_seen_at.isoformat() if d.last_seen_at else None,
        }
        for d in devices
    ]


@app.post("/api/v1/device-events")
async def create_device_event(
    body: CreateDeviceEventRequest,
    session: AsyncSession = Depends(db_with_tenant),
    x_tenant_id: str = Header(..., alias="X-Tenant-ID"),
) -> dict[str, Any]:
    """Append a fleet telemetry row (ingestion calls after error declare / batch upload)."""
    return await record_device_event(
        session,
        tenant_id=x_tenant_id,
        event_type=body.event_type,
        device_id=body.device_id,
        hostname=body.hostname,
        product=body.product,
        error_id=body.error_id,
        case_id=body.case_id,
        app_version=body.app_version,
    )


@app.get("/api/v1/device-events")
async def get_device_events(
    session: AsyncSession = Depends(db_with_tenant),
    x_tenant_id: str = Header(..., alias="X-Tenant-ID"),
    limit: int = Query(100, ge=1, le=500),
) -> list[dict]:
    return await list_device_events(session, tenant_id=x_tenant_id, limit=limit)


class RegisterBatchRequest(BaseModel):
    batch_id: str
    s3_uri: str
    checksum: str
    log_types: list[str] = Field(default_factory=lambda: ["raw_text"])


@app.post("/api/v1/cases/{case_id}/batches")
async def register_batch(
    case_id: str,
    body: RegisterBatchRequest,
    session: AsyncSession = Depends(db_with_tenant),
    x_tenant_id: str = Header(..., alias="X-Tenant-ID"),
) -> dict[str, str]:
    session.add(
        LogBatch(
            id=body.batch_id,
            case_id=case_id,
            tenant_id=x_tenant_id,
            s3_uri=body.s3_uri,
            checksum=body.checksum,
            log_types=body.log_types,
        )
    )
    await session.commit()
    return {"batch_id": body.batch_id}


class CollectionRequestBody(BaseModel):
    case_id: str
    device_id: Optional[str] = None
    manifest: dict


async def _resolve_collection_device_id(
    session: AsyncSession,
    *,
    tenant_id: str,
    case_id: str,
    device_id: Optional[str],
) -> Optional[str]:
    """Use a real devices.id only; unknown placeholders become NULL (FK-safe)."""
    if device_id in (None, "", "unknown-device"):
        device_id = None
    if device_id:
        result = await session.execute(
            select(Device.id).where(Device.id == device_id, Device.tenant_id == tenant_id)
        )
        if result.scalar_one_or_none():
            return device_id
        device_id = None
    case_row = await session.execute(select(Case.device_id).where(Case.id == case_id, Case.tenant_id == tenant_id))
    case_device = case_row.scalar_one_or_none()
    if case_device:
        result = await session.execute(
            select(Device.id).where(Device.id == case_device, Device.tenant_id == tenant_id)
        )
        if result.scalar_one_or_none():
            return case_device
    return None


@app.post("/api/v1/collection-requests")
async def create_collection_request(
    body: CollectionRequestBody,
    session: AsyncSession = Depends(db_with_tenant),
    x_tenant_id: str = Header(..., alias="X-Tenant-ID"),
) -> dict[str, str]:
    request_id = str(uuid.uuid4())
    resolved_device_id = await _resolve_collection_device_id(
        session, tenant_id=x_tenant_id, case_id=body.case_id, device_id=body.device_id
    )
    session.add(
        CollectionRequest(
            id=request_id,
            case_id=body.case_id,
            tenant_id=x_tenant_id,
            device_id=resolved_device_id,
            manifest=body.manifest,
            status=CollectionRequestStatus.QUEUED.value,
        )
    )
    await session.commit()
    return {"request_id": request_id}


@app.get("/api/v1/cases/{case_id}/collection-requests")
async def list_collection_requests(
    case_id: str, session: AsyncSession = Depends(db_with_tenant)
) -> list[dict]:
    result = await session.execute(
        select(CollectionRequest).where(CollectionRequest.case_id == case_id)
    )
    return [
        {
            "id": r.id,
            "status": r.status,
            "manifest": r.manifest,
            "artifact_s3_uri": r.artifact_s3_uri,
        }
        for r in result.scalars().all()
    ]


@app.get("/api/v1/devices/{device_id}/pending-commands")
async def pending_commands(
    device_id: str, session: AsyncSession = Depends(db_with_tenant)
) -> list[dict]:
    result = await session.execute(
        select(CollectionRequest).where(
            CollectionRequest.device_id == device_id,
            CollectionRequest.status == CollectionRequestStatus.QUEUED.value,
        )
    )
    return [
        {
            "request_id": r.id,
            "case_id": r.case_id,
            "manifest": r.manifest,
        }
        for r in result.scalars().all()
    ]


@app.post("/api/v1/resolutions")
async def save_resolution(
    case_id: str,
    playbook_id: str,
    confidence: float,
    tier: str,
    signature_hash: Optional[str] = None,
    session: AsyncSession = Depends(db_with_tenant),
    x_tenant_id: str = Header(..., alias="X-Tenant-ID"),
) -> dict[str, str]:
    res_id = str(uuid.uuid4())
    session.add(
        Resolution(
            id=res_id,
            case_id=case_id,
            tenant_id=x_tenant_id,
            playbook_id=playbook_id,
            confidence=confidence,
            tier=tier,
            signature_hash=signature_hash,
        )
    )
    result = await session.execute(select(Case).where(Case.id == case_id))
    case = result.scalar_one_or_none()
    if case:
        case.status = CaseStatus.RESOLVED.value
    await session.commit()
    return {"resolution_id": res_id}
