"""Jira Cloud adapter — API token auth, label-based deduplication."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Any, Optional

import httpx

from app.jira_labels import idempotency_key, jql_for_labels, portal_labels
from app.jira_routing import project_key_for_product


@dataclass
class JiraConfig:
    base_url: str
    email: str
    api_token: str
    issue_type: str = "Bug"

    @classmethod
    def from_env(cls) -> Optional["JiraConfig"]:
        base = os.environ.get("JIRA_BASE_URL", "").rstrip("/")
        email = os.environ.get("JIRA_EMAIL", "")
        token = os.environ.get("JIRA_API_TOKEN", "")
        if not base or not email or not token:
            return None
        return cls(
            base_url=base,
            email=email,
            api_token=token,
            issue_type=os.environ.get("JIRA_ISSUE_TYPE", "Bug"),
        )


@dataclass
class JiraIssueRef:
    key: str
    url: str
    created: bool


def _auth(config: JiraConfig) -> tuple[str, str]:
    return config.email, config.api_token


def _browse_url(config: JiraConfig, key: str) -> str:
    return f"{config.base_url}/browse/{key}"


def _description_doc(
    *,
    case_id: str,
    tenant_id: str,
    product: str,
    error_id: str,
    app_version: Optional[str],
    message: Optional[str],
    idem_key: str,
) -> dict[str, Any]:
    lines = [
        f"Portal case_id: {case_id}",
        f"Tenant: {tenant_id}",
        f"Product: {product}",
        f"Error ID: {error_id}",
        f"Idempotency: {idem_key}",
    ]
    if app_version:
        lines.append(f"App version: {app_version}")
    if message:
        lines.append(f"Message: {message}")
    text = "\n".join(lines)
    return {
        "type": "doc",
        "version": 1,
        "content": [{"type": "paragraph", "content": [{"type": "text", "text": text}]}],
    }


async def search_issue_by_labels(
    client: httpx.AsyncClient,
    config: JiraConfig,
    *,
    project_key: str,
    labels: list[str],
) -> Optional[str]:
    """Return existing issue key if labels match exactly."""
    jql = jql_for_labels(project_key, labels)
    # Jira Cloud enhanced search (v3)
    resp = await client.post(
        f"{config.base_url}/rest/api/3/search/jql",
        json={"jql": jql, "maxResults": 1, "fields": ["key"]},
        auth=_auth(config),
        headers={"Accept": "application/json", "Content-Type": "application/json"},
    )
    if resp.status_code == 404:
        # Older sites: legacy search
        resp = await client.get(
            f"{config.base_url}/rest/api/3/search",
            params={"jql": jql, "maxResults": 1, "fields": "key"},
            auth=_auth(config),
            headers={"Accept": "application/json"},
        )
    resp.raise_for_status()
    data = resp.json()
    issues = data.get("issues") or data.get("values") or []
    if not issues:
        return None
    first = issues[0]
    return first.get("key") or first.get("id")


async def create_issue(
    client: httpx.AsyncClient,
    config: JiraConfig,
    *,
    project_key: str,
    summary: str,
    description: dict[str, Any],
    labels: list[str],
) -> str:
    body = {
        "fields": {
            "project": {"key": project_key},
            "summary": summary,
            "issuetype": {"name": config.issue_type},
            "description": description,
            "labels": labels,
        }
    }
    resp = await client.post(
        f"{config.base_url}/rest/api/3/issue",
        json=body,
        auth=_auth(config),
        headers={"Accept": "application/json", "Content-Type": "application/json"},
    )
    resp.raise_for_status()
    key = resp.json().get("key")
    if not key:
        raise RuntimeError("Jira create issue response missing key")
    return key


async def ensure_jira_issue(
    *,
    tenant_id: str,
    case_id: str,
    product: str,
    error_id: str,
    app_version: Optional[str] = None,
    message: Optional[str] = None,
    config: Optional[JiraConfig] = None,
) -> Optional[JiraIssueRef]:
    """
    Find or create a Jira issue for (tenant, product, error_id).

    Dedup order: caller DB (via case-mgmt) → JQL label search → create with same labels.
    """
    cfg = config or JiraConfig.from_env()
    if cfg is None:
        return None

    project_key = project_key_for_product(product)
    labels = portal_labels(tenant_id=tenant_id, product=product, error_id=error_id)
    idem = idempotency_key(
        tenant_id=tenant_id, case_id=case_id, product=product, error_id=error_id
    )
    summary = f"[Portal] {error_id}"
    description = _description_doc(
        case_id=case_id,
        tenant_id=tenant_id,
        product=product,
        error_id=error_id,
        app_version=app_version,
        message=message,
        idem_key=idem,
    )

    async with httpx.AsyncClient(timeout=30.0) as client:
        existing_key = await search_issue_by_labels(
            client, cfg, project_key=project_key, labels=labels
        )
        if existing_key:
            return JiraIssueRef(key=existing_key, url=_browse_url(cfg, existing_key), created=False)

        key = await create_issue(
            client,
            cfg,
            project_key=project_key,
            summary=summary,
            description=description,
            labels=labels,
        )
        return JiraIssueRef(key=key, url=_browse_url(cfg, key), created=True)
