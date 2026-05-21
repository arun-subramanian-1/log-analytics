"""Per-(tenant, product, version, error_id) hourly throttling."""

from __future__ import annotations

import fnmatch
import os
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import yaml

from portal_shared.config import Settings
from portal_shared.models import ThrottleDecision
from portal_shared.redis_client import counter_incr

# In-memory fallback when Redis is unavailable (unit tests).
_memory_counters: dict[str, int] = {}


@dataclass
class ThrottleRule:
    product: str
    version: str
    error_id: str
    cap_per_hour: int


def _default_rules_path() -> Path:
    return Path(__file__).resolve().parents[1] / "config" / "throttling.yaml"


def load_rules(path: Optional[Path] = None) -> list[ThrottleRule]:
    rules_path = path or Path(os.environ.get("THROTTLING_RULES_PATH", str(_default_rules_path())))
    if not rules_path.is_file():
        return [ThrottleRule("*", "*", "*", 100)]
    raw = yaml.safe_load(rules_path.read_text()) or []
    rules: list[ThrottleRule] = []
    for entry in raw:
        match = entry.get("match", {})
        rules.append(
            ThrottleRule(
                product=str(match.get("product", "*")),
                version=str(match.get("version", "*")),
                error_id=str(match.get("error_id", "*")),
                cap_per_hour=int(entry.get("cap_per_hour", 100)),
            )
        )
    return rules


def _version_matches(rule_version: str, observed: str) -> bool:
    if rule_version in ("*", ""):
        return True
    if rule_version.startswith(">="):
        # POC: simple prefix compare on semver string
        min_v = rule_version[2:].strip()
        return observed >= min_v
    return fnmatch.fnmatch(observed, rule_version)


def select_rule(
    rules: list[ThrottleRule],
    *,
    product: str,
    version: str,
    error_id: str,
) -> ThrottleRule:
    for rule in rules:
        if not fnmatch.fnmatch(product, rule.product):
            continue
        if not _version_matches(rule.version, version):
            continue
        if not fnmatch.fnmatch(error_id, rule.error_id):
            continue
        return rule
    return ThrottleRule("*", "*", "*", 100)


def _hour_bucket() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%d%H")


def _counter_key(tenant_id: str, product: str, version: str, error_id: str) -> str:
    return f"throttle:{tenant_id}:{product}:{version}:{error_id}:{_hour_bucket()}"


async def evaluate_throttle(
    settings: Settings,
    *,
    tenant_id: str,
    product: str,
    version: str,
    error_id: str,
    rules: Optional[list[ThrottleRule]] = None,
    use_memory: bool = False,
) -> ThrottleDecision:
    rule = select_rule(rules or load_rules(), product=product, version=version, error_id=error_id)
    key = _counter_key(tenant_id, product, version, error_id)

    if use_memory:
        count = _memory_counters.get(key, 0) + 1
        _memory_counters[key] = count
    else:
        try:
            count = await counter_incr(settings, key, ttl=7200)
        except Exception:
            count = _memory_counters.get(key, 0) + 1
            _memory_counters[key] = count

    if count <= rule.cap_per_hour:
        return ThrottleDecision(decision="collect", reason="within_cap", retry_after_s=0)

    return ThrottleDecision(
        decision="count_only",
        reason=f"cap_exceeded:{count}>{rule.cap_per_hour}",
        retry_after_s=3600,
    )


def compute_source_url(
    *,
    template: Optional[str],
    commit_sha: Optional[str],
    product: Optional[str],
    callsite_file: Optional[str],
    callsite_line: Optional[int],
) -> Optional[str]:
    """Pure helper: render a template with the given commit_sha + callsite."""
    if not template or not commit_sha:
        return None
    path = callsite_file or ""
    line = callsite_line if callsite_line is not None else 0
    url = (
        template.replace("{commit_sha}", commit_sha)
        .replace("{product}", product or "")
        .replace("{path}", path)
        .replace("{line}", str(line))
    )
    return url


# --- Server-side per-(tenant, product) template resolver --------------------
#
# The source URL template is server-side configuration. Clients never send it.
# Different tenants can point at different git hosts (e.g. an internal
# Bitbucket server vs a public GitHub mirror) without touching the desktop
# install. Changing a template = edit YAML + restart ingestion; no client
# redeploy required.

@dataclass
class SourceUrlRule:
    tenant: str
    product: str
    template: str


def _default_source_url_rules_path() -> Path:
    return Path(__file__).resolve().parents[1] / "config" / "source_url_templates.yaml"


def load_source_url_rules(path: Optional[Path] = None) -> list[SourceUrlRule]:
    rules_path = path or Path(
        os.environ.get("SOURCE_URL_RULES_PATH", str(_default_source_url_rules_path()))
    )
    if not rules_path.is_file():
        return []
    raw = yaml.safe_load(rules_path.read_text()) or []
    rules: list[SourceUrlRule] = []
    for entry in raw:
        match = entry.get("match", {})
        template = entry.get("template")
        if not template:
            continue
        rules.append(
            SourceUrlRule(
                tenant=str(match.get("tenant", "*")),
                product=str(match.get("product", "*")),
                template=str(template),
            )
        )
    return rules


def select_source_url_template(
    rules: list[SourceUrlRule],
    *,
    tenant_id: str,
    product: Optional[str],
) -> Optional[str]:
    for rule in rules:
        if not fnmatch.fnmatch(tenant_id, rule.tenant):
            continue
        if product is not None and not fnmatch.fnmatch(product, rule.product):
            continue
        return rule.template
    return None


def resolve_source_url(
    *,
    tenant_id: str,
    product: Optional[str],
    commit_sha: Optional[str],
    callsite_file: Optional[str],
    callsite_line: Optional[int],
    rules: Optional[list[SourceUrlRule]] = None,
) -> Optional[str]:
    """Server-side resolver: look up the template, then render it."""
    if not commit_sha:
        return None
    template = select_source_url_template(
        rules if rules is not None else load_source_url_rules(),
        tenant_id=tenant_id,
        product=product,
    )
    return compute_source_url(
        template=template,
        commit_sha=commit_sha,
        product=product,
        callsite_file=callsite_file,
        callsite_line=callsite_line,
    )
