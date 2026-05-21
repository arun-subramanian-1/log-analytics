import re
import uuid
from datetime import datetime
from typing import Optional

from portal_shared.models import NormalizedEvent

LEVEL_PATTERN = re.compile(r"\b(DEBUG|INFO|WARN|WARNING|ERROR|FATAL|CRITICAL)\b", re.I)
ERROR_CODE_PATTERN = re.compile(r"(?:error[_\s]?code|errno)[=:\s]+([A-Z0-9_-]+)", re.I)
MODULE_PATTERN = re.compile(r"(?:module|component)[=:\s]+([^\s,;]+)", re.I)
STACK_PATTERN = re.compile(r"^\s*at\s+(.+?)(?:\(([^:]+):(\d+)\))?\s*$")
TIMESTAMP_PATTERN = re.compile(
    r"^(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)"
)


def _parse_timestamp(line: str) -> Optional[datetime]:
    m = TIMESTAMP_PATTERN.match(line)
    if not m:
        return None
    ts = m.group(1).replace(" ", "T")
    if ts.endswith("Z"):
        ts = ts[:-1] + "+00:00"
    try:
        return datetime.fromisoformat(ts)
    except ValueError:
        return None


def _detect_level(line: str) -> str:
    m = LEVEL_PATTERN.search(line)
    if m:
        level = m.group(1).upper()
        return "WARN" if level == "WARNING" else "FATAL" if level == "CRITICAL" else level
    if "error" in line.lower() or "exception" in line.lower():
        return "ERROR"
    return "INFO"


def parse_raw_text(
    content: str,
    batch_id: str,
    case_id: str,
    tenant_id: str,
) -> list[NormalizedEvent]:
    events: list[NormalizedEvent] = []
    current_stack: list[str] = []
    buffer_lines: list[str] = []
    default_ts = datetime.utcnow()

    def flush_buffer() -> None:
        nonlocal buffer_lines, current_stack
        if not buffer_lines:
            return
        message = "\n".join(buffer_lines)
        first = buffer_lines[0]
        ts = _parse_timestamp(first) or default_ts
        level = _detect_level(message)
        err_m = ERROR_CODE_PATTERN.search(message)
        mod_m = MODULE_PATTERN.search(message)
        source_file = None
        source_line = None
        stack_lines = [ln for ln in buffer_lines if STACK_PATTERN.match(ln)]
        if not stack_lines and current_stack:
            stack_lines = current_stack
        if stack_lines:
            sm = STACK_PATTERN.match(stack_lines[0])
            if sm and sm.group(2):
                source_file = sm.group(2)
                source_line = int(sm.group(3)) if sm.group(3) else None
        events.append(
            NormalizedEvent(
                event_id=str(uuid.uuid4()),
                batch_id=batch_id,
                case_id=case_id,
                tenant_id=tenant_id,
                timestamp=ts,
                level=level,
                message=message[:4000],
                error_code=err_m.group(1) if err_m else None,
                module=mod_m.group(1) if mod_m else None,
                source_file=source_file,
                source_line=source_line,
                structured_fields={"stack_lines": stack_lines} if stack_lines else {},
            )
        )
        buffer_lines = []
        current_stack = []

    for line in content.splitlines():
        if STACK_PATTERN.match(line):
            if buffer_lines:
                buffer_lines.append(line.rstrip())
            else:
                current_stack.append(line.strip())
            continue
        if line.strip() == "" and buffer_lines:
            flush_buffer()
            continue
        if buffer_lines and TIMESTAMP_PATTERN.match(line):
            flush_buffer()
        buffer_lines.append(line.rstrip())

    if buffer_lines:
        flush_buffer()

    return events
