"""ClientContext value object — attached on every desktop ingest (Lane A & B)."""

from __future__ import annotations

import json
from typing import Any, Optional

from pydantic import BaseModel, Field


class ClientContext(BaseModel):
    """Immutable context from enterprise desktop clients (product, version, license, layout)."""

    tenant_id: str
    product: str
    version: str
    event_time: Optional[str] = None
    sku: Optional[str] = None
    license_id: Optional[str] = None
    install_id: Optional[str] = None
    device_id: Optional[str] = None
    os: Optional[str] = None
    os_version: Optional[str] = None
    environment: Optional[str] = None
    release_channel: Optional[str] = None
    layout: Optional[str] = None
    commit_sha: Optional[str] = None
    build_hash: Optional[str] = None
    extra: dict[str, Any] = Field(default_factory=dict)


def parse_client_context_header(raw: Optional[str], fallback_tenant: str) -> Optional[ClientContext]:
    """Adapter: decode `X-Client-Context` JSON header from C++/agent uploads."""
    if not raw:
        return None
    try:
        data = json.loads(raw)
        data.setdefault("tenant_id", fallback_tenant)
        return ClientContext.model_validate(data)
    except (json.JSONDecodeError, ValueError):
        return None
