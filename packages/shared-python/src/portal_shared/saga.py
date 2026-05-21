"""Process-manager / Saga state for the troubleshooting lifecycle (orchestration sketch)."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class CaseLifecycleState(str, Enum):
    """Saga states for a support case — transitions driven by Kafka choreography."""

    OPEN = "open"
    INGESTING = "ingesting"
    ANALYZING = "analyzing"
    RESOLVED = "resolved"
    NEEDS_COLLECTION = "needs_collection"
    ESCALATED = "escalated"
    CLOSED = "closed"


class CaseLifecycleSaga(BaseModel):
    """
    Process Manager record: tracks multi-step flow across parser → correlation → resolution.

    Persisted in case-management today via `Case.status`; this model documents intended saga steps.
    """

    case_id: str
    tenant_id: str
    state: CaseLifecycleState = CaseLifecycleState.OPEN
    last_event: str | None = None
    compensations: list[str] = Field(default_factory=list)

    def on_batch_received(self) -> CaseLifecycleState:
        self.state = CaseLifecycleState.INGESTING
        self.last_event = "log.batch.received"
        return self.state

    def on_correlated(self, resolved: bool) -> CaseLifecycleState:
        self.state = CaseLifecycleState.RESOLVED if resolved else CaseLifecycleState.ANALYZING
        self.last_event = "log.correlated"
        return self.state

    def on_needs_collection(self) -> CaseLifecycleState:
        self.state = CaseLifecycleState.NEEDS_COLLECTION
        self.last_event = "diagnostic.requested"
        return self.state
