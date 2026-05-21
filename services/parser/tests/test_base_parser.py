from datetime import datetime

from app.parsers.base import BaseLogParser
from portal_shared.models import NormalizedEvent


class _LineParser(BaseLogParser):
    def should_flush(self, buffer: list[str], line: str) -> bool:
        return line.startswith("---")

    def include_in_buffer(self, line: str) -> bool:
        return bool(line.strip())

    def build_event(
        self, buffer: list[str], batch_id: str, case_id: str, tenant_id: str
    ) -> NormalizedEvent | None:
        if not buffer:
            return None
        return self._new_event(
            batch_id=batch_id,
            case_id=case_id,
            tenant_id=tenant_id,
            timestamp=datetime.utcnow(),
            level="INFO",
            message=" ".join(buffer),
        )


def test_base_parser_template_method() -> None:
    content = "line one\nline two\n---\nline three"
    events = _LineParser().parse(content, "b1", "c1", "t1")
    assert len(events) == 2
    assert events[0].message == "line one line two"
