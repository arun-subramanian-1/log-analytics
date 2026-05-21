from datetime import datetime
from typing import Any, Optional

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Tenant(Base):
    __tablename__ = "tenants"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Device(Base):
    """Fleet row keyed by installer device_id (devices.id). Hostname is metadata only."""

    __tablename__ = "devices"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"))
    hostname: Mapped[Optional[str]] = mapped_column(String(255))
    os: Mapped[Optional[str]] = mapped_column(String(32))
    os_version: Mapped[Optional[str]] = mapped_column(String(64))
    agent_version: Mapped[Optional[str]] = mapped_column(String(32))
    app_version: Mapped[Optional[str]] = mapped_column(String(64))
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DeviceEvent(Base):
    """One row per client publish (error declare, batch upload, etc.)."""

    __tablename__ = "device_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"))
    device_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("devices.id"))
    hostname: Mapped[Optional[str]] = mapped_column(String(255))
    product: Mapped[Optional[str]] = mapped_column(String(128))
    error_id: Mapped[Optional[str]] = mapped_column(String(256))
    case_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("cases.id"))
    event_type: Mapped[str] = mapped_column(String(64))
    app_version: Mapped[Optional[str]] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Case(Base):
    __tablename__ = "cases"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"))
    device_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("devices.id"))
    title: Mapped[Optional[str]] = mapped_column(String(512))
    status: Mapped[str] = mapped_column(String(32), default="open")
    app_version: Mapped[Optional[str]] = mapped_column(String(64))
    priority: Mapped[int] = mapped_column(Integer, default=3)
    assignee: Mapped[Optional[str]] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class LogBatch(Base):
    __tablename__ = "log_batches"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    case_id: Mapped[str] = mapped_column(String(36), ForeignKey("cases.id"))
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"))
    s3_uri: Mapped[Optional[str]] = mapped_column(Text)
    checksum: Mapped[Optional[str]] = mapped_column(String(64))
    log_types: Mapped[Optional[list]] = mapped_column(JSON)
    parsed_status: Mapped[str] = mapped_column(String(32), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CollectionRequest(Base):
    __tablename__ = "collection_requests"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    case_id: Mapped[str] = mapped_column(String(36), ForeignKey("cases.id"))
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"))
    device_id: Mapped[Optional[str]] = mapped_column(String(36), ForeignKey("devices.id"))
    manifest: Mapped[Optional[dict[str, Any]]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(32), default="pending")
    artifact_s3_uri: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))


class Resolution(Base):
    __tablename__ = "resolutions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    case_id: Mapped[str] = mapped_column(String(36), ForeignKey("cases.id"))
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"))
    playbook_id: Mapped[Optional[str]] = mapped_column(String(64))
    confidence: Mapped[Optional[float]] = mapped_column(Float)
    tier: Mapped[Optional[str]] = mapped_column(String(32))
    signature_hash: Mapped[Optional[str]] = mapped_column(String(64))
    applied_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ErrorCaseMapping(Base):
    """Maps (tenant, product, error_id) to a portal case — server-generated case_id."""

    __tablename__ = "error_case_mappings"
    __table_args__ = (UniqueConstraint("tenant_id", "product", "error_id", name="uq_error_case"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"))
    product: Mapped[str] = mapped_column(String(128))
    error_id: Mapped[str] = mapped_column(String(256))
    case_id: Mapped[str] = mapped_column(String(36), ForeignKey("cases.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ExternalTicket(Base):
    """Linked ITSM ticket (Jira issue key, etc.) for a portal case."""

    __tablename__ = "external_tickets"
    __table_args__ = (
        UniqueConstraint("case_id", "provider", name="uq_external_ticket_case_provider"),
        UniqueConstraint("tenant_id", "provider", "product", "error_id", name="uq_external_ticket_error"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"))
    case_id: Mapped[str] = mapped_column(String(36), ForeignKey("cases.id"))
    provider: Mapped[str] = mapped_column(String(32))
    external_key: Mapped[str] = mapped_column(String(64))
    external_url: Mapped[str] = mapped_column(Text)
    product: Mapped[str] = mapped_column(String(128))
    error_id: Mapped[str] = mapped_column(String(256))
    idempotency_key: Mapped[Optional[str]] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    tenant_id: Mapped[str] = mapped_column(String(36))
    user_id: Mapped[Optional[str]] = mapped_column(String(255))
    action: Mapped[str] = mapped_column(String(128))
    resource_type: Mapped[str] = mapped_column(String(64))
    resource_id: Mapped[str] = mapped_column(String(36))
    audit_metadata: Mapped[Optional[dict]] = mapped_column("metadata", JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
