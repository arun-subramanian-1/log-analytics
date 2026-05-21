from datetime import datetime
from typing import Any, Optional  # noqa: F401 used by DiagnosticRequestedEvent

from pydantic import BaseModel, Field

from portal_shared.client_context import ClientContext
from portal_shared.models import (
    ClientErrorReport,
    CollectionManifest,
    DiagnosticResult,
    FailureSignature,
    LogBatchMetadata,
    NormalizedEvent,
    ResolutionResult,
)


class KafkaTopics:
    AGENT_WORKFLOW_COMPLETED = "agent.workflow.completed"
    CLIENT_ERROR_COUNTED = "client.error.counted"
    CLIENT_ERROR_DECLARED = "client.error.declared"
    LOG_BATCH_RECEIVED = "log.batch.received"
    LOG_BATCH_PARSED = "log.batch.parsed"
    LOG_CORRELATED = "log.correlated"
    FAILURE_SIGNATURE_DETECTED = "failure.signature.detected"
    RESOLUTION_MATCHED = "resolution.matched"
    DIAGNOSTIC_REQUESTED = "diagnostic.requested"
    COLLECTION_COMPLETED = "collection.completed"


class ClientErrorDeclaredEvent(BaseModel):
    """Lane B ingest: stable error_id + ClientContext (choreography entry)."""

    event_type: str = "client.error.declared"
    case_id: str
    tenant_id: str
    report: ClientErrorReport
    client_context: Optional[ClientContext] = None
    emitted_at: datetime = Field(default_factory=datetime.utcnow)


class ClientErrorCountedEvent(BaseModel):
    """Throttled occurrence — counted only, body not persisted."""

    event_type: str = "client.error.counted"
    case_id: str
    tenant_id: str
    report: ClientErrorReport
    client_context: Optional[ClientContext] = None
    throttle_reason: str = ""
    emitted_at: datetime = Field(default_factory=datetime.utcnow)


class LogBatchReceivedEvent(BaseModel):
    event_type: str = "log.batch.received"
    batch: LogBatchMetadata
    tenant_id: str
    emitted_at: datetime = Field(default_factory=datetime.utcnow)


class LogBatchParsedEvent(BaseModel):
    event_type: str = "log.batch.parsed"
    batch_id: str
    case_id: str
    tenant_id: str
    events: list[NormalizedEvent]
    event_count: int
    emitted_at: datetime = Field(default_factory=datetime.utcnow)


class LogCorrelatedEvent(BaseModel):
    event_type: str = "log.correlated"
    batch_id: str
    case_id: str
    tenant_id: str
    signatures: list[FailureSignature]
    emitted_at: datetime = Field(default_factory=datetime.utcnow)


class FailureSignatureDetectedEvent(BaseModel):
    event_type: str = "failure.signature.detected"
    case_id: str
    tenant_id: str
    signature: FailureSignature
    emitted_at: datetime = Field(default_factory=datetime.utcnow)


class ResolutionMatchedEvent(BaseModel):
    event_type: str = "resolution.matched"
    case_id: str
    tenant_id: str
    resolution: ResolutionResult
    emitted_at: datetime = Field(default_factory=datetime.utcnow)


class DiagnosticRequestedEvent(BaseModel):
    event_type: str = "diagnostic.requested"
    case_id: str
    tenant_id: str
    diagnostic: DiagnosticResult | dict[str, Any] | None = None
    emitted_at: datetime = Field(default_factory=datetime.utcnow)


class AgentWorkflowCompletedEvent(BaseModel):
    """Emitted after multi-agent diagnostic pipeline finishes."""

    event_type: str = "agent.workflow.completed"
    case_id: str
    tenant_id: str
    agent_trace: list[dict[str, Any]] = Field(default_factory=list)
    diagnostic: DiagnosticResult | None = None
    emitted_at: datetime = Field(default_factory=datetime.utcnow)


class CollectionCompletedEvent(BaseModel):
    event_type: str = "collection.completed"
    request_id: str
    case_id: str
    tenant_id: str
    device_id: str
    artifact_s3_uri: str
    emitted_at: datetime = Field(default_factory=datetime.utcnow)


class AuditEvent(BaseModel):
    tenant_id: str
    user_id: Optional[str]
    action: str
    resource_type: str
    resource_id: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    emitted_at: datetime = Field(default_factory=datetime.utcnow)
