from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from portal_shared.client_context import ClientContext


class LogType(str, Enum):
    RAW_TEXT = "raw_text"
    WINDOWS_EVENT = "windows_event"
    MACOS_UNIFIED = "macos_unified"


class CaseStatus(str, Enum):
    OPEN = "open"
    ANALYZING = "analyzing"
    RESOLVED = "resolved"
    NEEDS_COLLECTION = "needs_collection"
    ESCALATED = "escalated"
    CLOSED = "closed"


class CollectionRequestStatus(str, Enum):
    PENDING = "pending"
    QUEUED = "queued"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class NormalizedEvent(BaseModel):
    event_id: str
    batch_id: str
    case_id: str
    tenant_id: str
    timestamp: datetime
    level: str
    component: Optional[str] = None
    message: str
    error_code: Optional[str] = None
    module: Optional[str] = None
    source_file: Optional[str] = None
    source_line: Optional[int] = None
    structured_fields: dict[str, Any] = Field(default_factory=dict)
    raw_pointer: Optional[str] = None


class FailureSignature(BaseModel):
    signature_hash: str
    error_code: Optional[str] = None
    module: Optional[str] = None
    message_pattern: Optional[str] = None
    app_version_min: Optional[str] = None
    app_version_max: Optional[str] = None
    confidence: float = 0.0
    event_ids: list[str] = Field(default_factory=list)


class PlaybookStep(BaseModel):
    order: int
    title: str
    description: str
    optional_link: Optional[str] = None


class Playbook(BaseModel):
    playbook_id: str
    title: str
    root_cause: str
    steps: list[PlaybookStep]
    estimated_minutes: int = 15
    tags: list[str] = Field(default_factory=list)


class ResolutionResult(BaseModel):
    case_id: str
    playbook: Optional[Playbook] = None
    confidence: float
    tier: str  # "rule" | "similarity" | "none"
    signature_hash: Optional[str] = None


class EvidenceType(str, Enum):
    FILE = "file"
    LOG = "log"
    REGISTRY = "registry"
    PLIST = "plist"
    ENV = "env"
    STATE = "state"


class EvidenceItem(BaseModel):
    type: EvidenceType
    path_glob: Optional[str] = None
    channel: Optional[str] = None
    provider: Optional[str] = None
    registry_key: Optional[str] = None
    plist_key: Optional[str] = None
    env_var: Optional[str] = None
    hours: Optional[int] = None
    reason: str
    priority: int = 1


class CollectionManifest(BaseModel):
    request_id: str
    case_id: str
    tenant_id: str
    device_id: Optional[str] = None
    items: list[EvidenceItem]
    safe_to_auto_collect: bool = True
    customer_message: str
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Hypothesis(BaseModel):
    id: str
    summary: str
    confidence: float


class DiagnosticResult(BaseModel):
    case_id: str
    hypotheses: list[Hypothesis]
    manifest: CollectionManifest
    model_version: Optional[str] = None


class DeviceRegistration(BaseModel):
    device_id: str
    tenant_id: str
    hostname: str
    os: str
    os_version: str
    agent_version: str
    app_version: Optional[str] = None


class Callsite(BaseModel):
    file: Optional[str] = None
    line: Optional[int] = None
    function: Optional[str] = None


class ClientErrorReport(BaseModel):
    """Lane B: client-declared stable error_id (insights-desktop, future SDK)."""

    error_id: str
    error_instance_id: Optional[str] = None
    severity: str = "error"
    message: str
    callsite: Optional[Callsite] = None
    idempotency_key: Optional[str] = None


class ThrottleDecision(BaseModel):
    decision: str  # "collect" | "count_only"
    reason: str = ""
    retry_after_s: int = 0


class ErrorReportResponse(BaseModel):
    case_id: str
    throttle: ThrottleDecision
    jira_url: Optional[str] = None
    jira_linked: bool = False
    jira_error: Optional[str] = None
    source_url: Optional[str] = None
    reverse_payload_url: Optional[str] = None


class LogBatchMetadata(BaseModel):
    batch_id: str
    case_id: str
    tenant_id: str
    device_id: Optional[str] = None
    log_types: list[LogType]
    s3_uri: str
    checksum: str
    app_version: Optional[str] = None
    client_context: Optional[ClientContext] = None
    client_error_id: Optional[str] = None
    received_at: datetime = Field(default_factory=datetime.utcnow)
