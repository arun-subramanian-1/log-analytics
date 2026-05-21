import uuid
from typing import Any, Optional

import httpx
from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from pydantic import BaseModel

from portal_shared.client_context import ClientContext, parse_client_context_header
from app.device_events import record_device_event as emit_device_event
from portal_shared.config import get_settings
from portal_shared.events import (
    ClientErrorCountedEvent,
    ClientErrorDeclaredEvent,
    KafkaTopics,
    LogBatchReceivedEvent,
)
from portal_shared.kafka_client import KafkaProducerClient
from portal_shared.models import (
    ClientErrorReport,
    ErrorReportResponse,
    LogBatchMetadata,
    LogType,
)
from app.case_resolve import resolve_case_id_for_error
from app.jira_link import resolve_jira_link
from app.reverse_payload_registry import resolve_reverse_payload_url
from app.reverse_payload_signing import load_manifest_commands, sign_manifest_payload
from app.throttling import evaluate_throttle, resolve_source_url
from portal_shared.observability import instrument_fastapi, setup_observability
from portal_shared.redis_client import idempotency_check
from portal_shared.s3_client import compute_checksum, upload_bytes

settings = get_settings()
setup_observability(settings)
app = FastAPI(title="Ingestion Service", version="0.1.0")
instrument_fastapi(app, settings)
_producer: Optional[KafkaProducerClient] = None


@app.on_event("startup")
async def startup() -> None:
    global _producer
    _producer = KafkaProducerClient(settings)
    await _producer.start()


@app.on_event("shutdown")
async def shutdown() -> None:
    if _producer:
        await _producer.stop()


class AgentRegisterRequest(BaseModel):
    tenant_id: str
    device_id: Optional[str] = None
    hostname: str
    os: str
    os_version: str
    agent_version: str
    app_version: Optional[str] = None


class AgentHeartbeatRequest(BaseModel):
    tenant_id: str
    device_id: str


class LogBatchUploadResponse(BaseModel):
    batch_id: str
    s3_uri: str
    checksum: str
    case_id: str


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "ingestion"}


@app.post("/api/v1/agent/register")
async def agent_register(body: AgentRegisterRequest) -> dict[str, Any]:
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{settings.case_management_url}/api/v1/devices",
            json={
                "device_id": body.device_id,
                "hostname": body.hostname,
                "os": body.os,
                "os_version": body.os_version,
                "agent_version": body.agent_version,
                "app_version": body.app_version,
            },
            headers={"X-Tenant-ID": body.tenant_id},
        )
        resp.raise_for_status()
        return resp.json()


@app.post("/api/v1/agent/heartbeat")
async def agent_heartbeat(body: AgentHeartbeatRequest) -> dict[str, str]:
    async with httpx.AsyncClient() as client:
        resp = await client.post(
            f"{settings.case_management_url}/api/v1/devices/{body.device_id}/heartbeat",
            headers={"X-Tenant-ID": body.tenant_id},
        )
        resp.raise_for_status()
        return resp.json()


@app.post("/api/v1/batches/upload", response_model=LogBatchUploadResponse)
async def upload_batch(
    case_id: Optional[str] = Form(None),
    error_id: Optional[str] = Form(None),
    product: Optional[str] = Form(None),
    log_type: str = Form("raw_text"),
    file: UploadFile = File(...),
    x_tenant_id: str = Header(..., alias="X-Tenant-ID"),
    x_device_id: Optional[str] = Header(None, alias="X-Device-ID"),
    x_client_context: Optional[str] = Header(None, alias="X-Client-Context"),
    app_version: Optional[str] = Form(None),
) -> LogBatchUploadResponse:
    client_ctx = parse_client_context_header(x_client_context, x_tenant_id)
    resolved_product = product or (client_ctx.product if client_ctx else None)
    resolved_version = app_version or (client_ctx.version if client_ctx else None)

    if not case_id:
        if not error_id:
            raise HTTPException(400, "case_id or error_id required")
        if not resolved_product:
            raise HTTPException(400, "product required when resolving case_id from error_id")
        try:
            case_id = await resolve_case_id_for_error(
                settings,
                tenant_id=x_tenant_id,
                product=resolved_product,
                error_id=error_id,
                app_version=resolved_version,
            )
        except httpx.HTTPStatusError as exc:
            raise HTTPException(exc.response.status_code, "case resolution failed") from exc

    batch_id = str(uuid.uuid4())
    if not await idempotency_check(settings, f"batch:{batch_id}"):
        raise HTTPException(409, "Duplicate batch")

    data = await file.read()
    checksum = compute_checksum(data)
    key = f"{x_tenant_id}/raw/{case_id}/{batch_id}"
    s3_uri = upload_bytes(settings, settings.s3_raw_bucket, key, data, file.content_type or "text/plain")

    async with httpx.AsyncClient() as client:
        await client.post(
            f"{settings.case_management_url}/api/v1/cases/{case_id}/batches",
            json={
                "batch_id": batch_id,
                "s3_uri": s3_uri,
                "checksum": checksum,
                "log_types": [log_type],
            },
            headers={"X-Tenant-ID": x_tenant_id},
        )

    if client_ctx and x_device_id:
        client_ctx.device_id = x_device_id
    batch = LogBatchMetadata(
        batch_id=batch_id,
        case_id=case_id,
        tenant_id=x_tenant_id,
        device_id=x_device_id,
        log_types=[LogType(log_type)],
        s3_uri=s3_uri,
        checksum=checksum,
        app_version=app_version or (client_ctx.version if client_ctx else None),
        client_context=client_ctx,
    )
    event = LogBatchReceivedEvent(batch=batch, tenant_id=x_tenant_id)
    if _producer:
        await _producer.publish(
            KafkaTopics.LOG_BATCH_RECEIVED,
            event,
            key=f"{x_tenant_id}:{x_device_id or case_id}",
        )

    await emit_device_event(
        settings,
        tenant_id=x_tenant_id,
        event_type="batch_uploaded",
        device_id=x_device_id or (client_ctx.device_id if client_ctx else None),
        product=resolved_product,
        error_id=error_id,
        case_id=case_id,
        app_version=resolved_version,
    )

    return LogBatchUploadResponse(
        batch_id=batch_id, s3_uri=s3_uri, checksum=checksum, case_id=case_id
    )


class DeclareErrorRequest(BaseModel):
    """Client error report — case_id is server-assigned, not accepted from client."""

    report: ClientErrorReport
    client_context: Optional[ClientContext] = None

    model_config = {"extra": "forbid"}


@app.post("/api/v1/errors", response_model=ErrorReportResponse)
async def declare_client_error(
    body: DeclareErrorRequest,
    x_tenant_id: str = Header(..., alias="X-Tenant-ID"),
    x_client_context: Optional[str] = Header(None, alias="X-Client-Context"),
) -> ErrorReportResponse:
    """Lane B: server-generated case_id + throttling decision."""
    client_ctx = body.client_context or parse_client_context_header(x_client_context, x_tenant_id)
    if client_ctx is None:
        raise HTTPException(400, "client_context required")
    if client_ctx.tenant_id != x_tenant_id:
        raise HTTPException(400, "tenant_id mismatch")

    product = client_ctx.product
    version = client_ctx.version
    error_id = body.report.error_id

    async with httpx.AsyncClient() as client:
        case_resp = await client.post(
            f"{settings.case_management_url}/api/v1/cases/find-or-create-for-error",
            json={
                "product": product,
                "error_id": error_id,
                "app_version": version,
            },
            headers={"X-Tenant-ID": x_tenant_id},
        )
        case_resp.raise_for_status()
        case_data = case_resp.json()

    case_id = case_data["case_id"]
    throttle = await evaluate_throttle(
        settings,
        tenant_id=x_tenant_id,
        product=product,
        version=version,
        error_id=error_id,
    )

    callsite_file = body.report.callsite.file if body.report.callsite else None
    callsite_line = body.report.callsite.line if body.report.callsite else None
    source_url = resolve_source_url(
        tenant_id=x_tenant_id,
        product=product,
        commit_sha=client_ctx.commit_sha,
        callsite_file=callsite_file,
        callsite_line=callsite_line,
    )

    if throttle.decision == "count_only":
        if _producer:
            await _producer.publish(
                KafkaTopics.CLIENT_ERROR_COUNTED,
                ClientErrorCountedEvent(
                    case_id=case_id,
                    tenant_id=x_tenant_id,
                    report=body.report,
                    client_context=client_ctx,
                    throttle_reason=throttle.reason,
                ),
                key=x_tenant_id,
            )
    else:
        if _producer:
            await _producer.publish(
                KafkaTopics.CLIENT_ERROR_DECLARED,
                ClientErrorDeclaredEvent(
                    case_id=case_id,
                    tenant_id=x_tenant_id,
                    report=body.report,
                    client_context=client_ctx,
                ),
                key=x_tenant_id,
            )

    reverse_url = resolve_reverse_payload_url(settings, product=product, error_id=error_id)

    jira_url, jira_linked, jira_error = await resolve_jira_link(
        settings,
        case_id=case_id,
        tenant_id=x_tenant_id,
        product=product,
        error_id=error_id,
        app_version=version,
        message=body.report.message,
    )

    await emit_device_event(
        settings,
        tenant_id=x_tenant_id,
        event_type="error_counted" if throttle.decision == "count_only" else "error_declared",
        device_id=client_ctx.device_id,
        product=product,
        error_id=error_id,
        case_id=case_id,
        app_version=version,
    )

    return ErrorReportResponse(
        case_id=case_id,
        throttle=throttle,
        jira_url=jira_url,
        jira_linked=jira_linked,
        jira_error=jira_error,
        source_url=source_url,
        reverse_payload_url=reverse_url,
    )


@app.get("/api/v1/reverse-payload-manifests/{manifest_id}")
async def get_reverse_payload_manifest(manifest_id: str) -> dict:
    """Signed diagnostic manifest for collector (Ed25519)."""
    commands = load_manifest_commands(manifest_id)
    if not commands:
        raise HTTPException(404, "manifest not found")
    signed = sign_manifest_payload(commands)
    if not signed:
        raise HTTPException(503, "reverse payload signing not configured")
    return signed


@app.get("/api/v1/devices/{device_id}/commands")
async def poll_commands(
    device_id: str,
    x_tenant_id: str = Header(..., alias="X-Tenant-ID"),
) -> list[dict]:
    async with httpx.AsyncClient() as client:
        resp = await client.get(
            f"{settings.case_management_url}/api/v1/devices/{device_id}/pending-commands",
            headers={"X-Tenant-ID": x_tenant_id},
        )
        resp.raise_for_status()
        return resp.json()


@app.post("/api/v1/collection/{request_id}/artifact")
async def upload_artifact(
    request_id: str,
    device_id: str = Form(...),
    case_id: str = Form(...),
    file: UploadFile = File(...),
    x_tenant_id: str = Header(..., alias="X-Tenant-ID"),
) -> dict[str, str]:
    data = await file.read()
    key = f"{x_tenant_id}/artifacts/{case_id}/{request_id}"
    s3_uri = upload_bytes(settings, settings.s3_artifacts_bucket, key, data)
    if _producer:
        from portal_shared.events import CollectionCompletedEvent

        await _producer.publish(
            KafkaTopics.COLLECTION_COMPLETED,
            CollectionCompletedEvent(
                request_id=request_id,
                case_id=case_id,
                tenant_id=x_tenant_id,
                device_id=device_id,
                artifact_s3_uri=s3_uri,
            ),
            key=x_tenant_id,
        )
    return {"artifact_s3_uri": s3_uri}
