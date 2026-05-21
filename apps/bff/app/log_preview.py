"""Fetch a short text excerpt from a raw log object in S3 (LocalStack in dev)."""

from __future__ import annotations

from portal_shared.config import Settings
from portal_shared.s3_client import download_bytes

_MAX_BYTES = 16_384


def parse_s3_uri(s3_uri: str) -> tuple[str, str] | None:
    if not s3_uri.startswith("s3://"):
        return None
    path = s3_uri[5:]
    if "/" not in path:
        return None
    bucket, key = path.split("/", 1)
    return bucket, key


def fetch_log_excerpt(settings: Settings, s3_uri: str, *, max_bytes: int = _MAX_BYTES) -> str | None:
    parsed = parse_s3_uri(s3_uri)
    if not parsed:
        return None
    bucket, key = parsed
    try:
        data = download_bytes(settings, bucket, key)
        text = data[:max_bytes].decode("utf-8", errors="replace")
        if len(data) > max_bytes:
            text += "\n… (truncated)"
        return text
    except Exception:
        return None
