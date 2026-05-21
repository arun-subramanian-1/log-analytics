"""Strategy registry: select parser by LogType at runtime."""

from __future__ import annotations

from typing import Callable

from portal_shared.models import LogType, NormalizedEvent

from app.parsers.macos_unified import parse_macos_unified
from app.parsers.raw_text import parse_raw_text
from app.parsers.windows_event import parse_windows_event_json

ParserFn = Callable[[str, str, str, str], list[NormalizedEvent]]


class ParserRegistry:
    """Registry + Strategy: maps log format to parser function."""

    def __init__(self) -> None:
        self._strategies: dict[str, ParserFn] = {}

    def register(self, log_type: str | LogType, fn: ParserFn) -> None:
        key = log_type.value if isinstance(log_type, LogType) else log_type
        self._strategies[key] = fn

    def parse(
        self,
        log_type: str | LogType,
        content: str,
        batch_id: str,
        case_id: str,
        tenant_id: str,
    ) -> list[NormalizedEvent]:
        key = log_type.value if isinstance(log_type, LogType) else log_type
        fn = self._strategies.get(key)
        if not fn:
            return []
        return fn(content, batch_id, case_id, tenant_id)


def default_registry() -> ParserRegistry:
    reg = ParserRegistry()
    reg.register(LogType.RAW_TEXT, parse_raw_text)
    reg.register(LogType.WINDOWS_EVENT, parse_windows_event_json)
    reg.register(LogType.MACOS_UNIFIED, parse_macos_unified)
    return reg
