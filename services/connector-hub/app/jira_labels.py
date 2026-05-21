"""Stable Jira labels for idempotent issue lookup (no webhooks)."""

from __future__ import annotations

import hashlib
import re


def _sanitize_token(value: str, max_len: int = 120) -> str:
    """Jira labels: alphanumeric, hyphen, underscore."""
    token = re.sub(r"[^A-Za-z0-9_-]+", "_", value.strip())
    token = re.sub(r"_+", "_", token).strip("_")
    return (token or "unknown")[:max_len]


def portal_labels(*, tenant_id: str, product: str, error_id: str) -> list[str]:
    """Labels uniquely identifying (tenant, product, error_id) across the Jira site."""
    return [
        "panw-portal",
        f"portal-tenant-{_sanitize_token(tenant_id)}",
        f"portal-product-{_sanitize_token(product)}",
        f"portal-error-{_sanitize_token(error_id)}",
    ]


def idempotency_key(*, tenant_id: str, case_id: str, product: str, error_id: str) -> str:
    raw = f"{tenant_id}|{case_id}|{product}|{error_id}|create"
    return hashlib.sha256(raw.encode()).hexdigest()


def jql_for_labels(project_key: str, labels: list[str]) -> str:
    clauses = [f'project = "{project_key}"'] + [f'labels = "{label}"' for label in labels]
    return " AND ".join(clauses)
