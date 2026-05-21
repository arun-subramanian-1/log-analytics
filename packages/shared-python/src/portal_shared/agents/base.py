"""AI agent framework: context, tools, and base agent contract."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional

from portal_shared.config import Settings


@dataclass
class AgentContext:
    """Shared state passed through the agent pipeline."""

    case_id: str
    tenant_id: str
    device_id: str = "unknown-device"
    error_code: Optional[str] = None
    module: Optional[str] = None
    signature_summary: str = ""
    signature_hash: Optional[str] = None
    client_product: Optional[str] = None
    notes: dict[str, Any] = field(default_factory=dict)


@dataclass
class AgentStepResult:
    agent_name: str
    success: bool
    output: dict[str, Any] = field(default_factory=dict)
    message: str = ""


class BaseAgent(ABC):
    """Single-purpose agent (triage, root-cause, collection, copilot)."""

    name: str = "base"

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @abstractmethod
    async def run(self, ctx: AgentContext) -> AgentStepResult: ...
