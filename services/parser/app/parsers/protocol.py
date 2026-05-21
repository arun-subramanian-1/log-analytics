"""Strategy pattern: one parser implementation per LogType."""

from __future__ import annotations

from typing import Protocol

from portal_shared.models import LogType, NormalizedEvent


class LogParserStrategy(Protocol):
    log_type: LogType

    def parse(
        self,
        content: str,
        batch_id: str,
        case_id: str,
        tenant_id: str,
    ) -> list[NormalizedEvent]: ...
