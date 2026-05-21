from typing import get_type_hints

from app.parsers.protocol import LogParserStrategy


def test_log_parser_strategy_protocol() -> None:
    hints = get_type_hints(LogParserStrategy.parse)
    assert "return" in hints
