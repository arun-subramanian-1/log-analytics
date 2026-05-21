"""Template Method: shared line-walking skeleton; subclasses implement hooks."""

from __future__ import annotations

import uuid
from abc import ABC, abstractmethod
from datetime import datetime

from portal_shared.models import NormalizedEvent


class BaseLogParser(ABC):
    """Template Method base — `parse()` orchestrates line iteration and event materialization."""

    def parse(
        self,
        content: str,
        batch_id: str,
        case_id: str,
        tenant_id: str,
    ) -> list[NormalizedEvent]:
        events: list[NormalizedEvent] = []
        buffer: list[str] = []
        for line in self.iter_lines(content):
            if self.should_flush(buffer, line):
                if evt := self.build_event(buffer, batch_id, case_id, tenant_id):
                    events.append(evt)
                buffer = []
            if self.include_in_buffer(line):
                buffer.append(line)
        if buffer:
            if evt := self.build_event(buffer, batch_id, case_id, tenant_id):
                events.append(evt)
        return events

    def iter_lines(self, content: str) -> list[str]:
        return [ln.rstrip() for ln in content.splitlines()]

    @abstractmethod
    def should_flush(self, buffer: list[str], line: str) -> bool: ...

    @abstractmethod
    def include_in_buffer(self, line: str) -> bool: ...

    @abstractmethod
    def build_event(
        self,
        buffer: list[str],
        batch_id: str,
        case_id: str,
        tenant_id: str,
    ) -> NormalizedEvent | None: ...

    def _new_event(
        self,
        *,
        batch_id: str,
        case_id: str,
        tenant_id: str,
        timestamp: datetime,
        level: str,
        message: str,
        **kwargs,
    ) -> NormalizedEvent:
        return NormalizedEvent(
            event_id=str(uuid.uuid4()),
            batch_id=batch_id,
            case_id=case_id,
            tenant_id=tenant_id,
            timestamp=timestamp,
            level=level,
            message=message[:4000],
            **kwargs,
        )
