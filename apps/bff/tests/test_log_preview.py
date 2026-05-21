from unittest.mock import patch

from app.log_preview import fetch_log_excerpt, parse_s3_uri
from portal_shared.config import Settings


def test_parse_s3_uri() -> None:
    assert parse_s3_uri("s3://portal-raw-logs/t1/raw/c1/b1") == (
        "portal-raw-logs",
        "t1/raw/c1/b1",
    )
    assert parse_s3_uri("http://x") is None


def test_fetch_log_excerpt() -> None:
    settings = Settings()
    with patch("app.log_preview.download_bytes", return_value=b"line1\nline2"):
        text = fetch_log_excerpt(settings, "s3://b/k")
    assert "line1" in (text or "")
