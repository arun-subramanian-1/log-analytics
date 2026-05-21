import json
import uuid
from datetime import datetime

from portal_shared.models import NormalizedEvent


def parse_macos_unified(
    content: str,
    batch_id: str,
    case_id: str,
    tenant_id: str,
) -> list[NormalizedEvent]:
    """Parse JSON lines exported via `log show --style json`."""
    events: list[NormalizedEvent] = []
    try:
        data = json.loads(content)
        records = data if isinstance(data, list) else data.get("events", [data])
    except json.JSONDecodeError:
        records = []
        for line in content.splitlines():
            if line.strip():
                try:
                    records.append(json.loads(line))
                except json.JSONDecodeError:
                    continue

    for record in records:
        ts_str = record.get("timestamp") or record.get("time")
        try:
            ts = datetime.fromisoformat(ts_str.replace("Z", "+00:00")) if ts_str else datetime.utcnow()
        except (ValueError, AttributeError, TypeError):
            ts = datetime.utcnow()
        events.append(
            NormalizedEvent(
                event_id=str(uuid.uuid4()),
                batch_id=batch_id,
                case_id=case_id,
                tenant_id=tenant_id,
                timestamp=ts,
                level=(record.get("messageType") or record.get("level", "info")).upper(),
                component=record.get("subsystem") or record.get("category"),
                message=record.get("eventMessage") or record.get("message", ""),
                structured_fields=record,
            )
        )
    return events
