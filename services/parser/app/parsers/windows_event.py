import json
import uuid
from datetime import datetime

from portal_shared.models import NormalizedEvent


def parse_windows_event_json(
    content: str,
    batch_id: str,
    case_id: str,
    tenant_id: str,
) -> list[NormalizedEvent]:
    events: list[NormalizedEvent] = []
    for line in content.strip().splitlines():
        if not line.strip():
            continue
        try:
            record = json.loads(line)
        except json.JSONDecodeError:
            continue
        ts_str = record.get("TimeCreated") or record.get("timestamp")
        try:
            ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00")) if ts_str else datetime.utcnow()
        except (ValueError, AttributeError):
            ts = datetime.utcnow()
        level_map = {1: "INFO", 2: "ERROR", 3: "WARN", 4: "INFO"}
        level_id = record.get("Level") or record.get("level", 4)
        level = level_map.get(level_id, "INFO") if isinstance(level_id, int) else str(level_id).upper()
        events.append(
            NormalizedEvent(
                event_id=str(uuid.uuid4()),
                batch_id=batch_id,
                case_id=case_id,
                tenant_id=tenant_id,
                timestamp=ts,
                level=level,
                component=record.get("ProviderName") or record.get("provider"),
                message=record.get("Message") or record.get("message", ""),
                error_code=str(record.get("EventID") or record.get("event_id", "")),
                structured_fields=record,
            )
        )
    return events
