"""Resolve signed reverse-payload manifest URLs per product/error_id."""

from __future__ import annotations

import fnmatch
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import yaml

from portal_shared.config import Settings


@dataclass
class ReversePayloadRule:
    product: str
    error_id: str
    manifest_id: str


def _default_rules_path() -> Path:
    return Path(__file__).resolve().parents[1] / "config" / "reverse_payloads.yaml"


def load_rules(path: Optional[Path] = None) -> list[ReversePayloadRule]:
    rules_path = path or Path(os.environ.get("REVERSE_PAYLOAD_RULES_PATH", str(_default_rules_path())))
    if not rules_path.is_file():
        return []
    raw = yaml.safe_load(rules_path.read_text()) or []
    rules: list[ReversePayloadRule] = []
    for entry in raw:
        match = entry.get("match", {})
        rules.append(
            ReversePayloadRule(
                product=str(match.get("product", "*")),
                error_id=str(match.get("error_id", "*")),
                manifest_id=str(entry.get("manifest_id", "")),
            )
        )
    return rules


def select_manifest_id(
    rules: list[ReversePayloadRule],
    *,
    product: str,
    error_id: str,
) -> Optional[str]:
    for rule in rules:
        if not fnmatch.fnmatch(product, rule.product):
            continue
        if not fnmatch.fnmatch(error_id, rule.error_id):
            continue
        if rule.manifest_id:
            return rule.manifest_id
    return None


def resolve_reverse_payload_url(settings: Settings, *, product: str, error_id: str) -> Optional[str]:
    manifest_id = select_manifest_id(load_rules(), product=product, error_id=error_id)
    if not manifest_id:
        return None
    base = os.environ.get("INGESTION_PUBLIC_URL", settings.ingestion_url).rstrip("/")
    return f"{base}/api/v1/reverse-payload-manifests/{manifest_id}"
