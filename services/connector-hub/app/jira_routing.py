"""Product → Jira project key routing."""

from __future__ import annotations

import fnmatch
import os
from pathlib import Path
from typing import Optional

import yaml


def _default_path() -> Path:
    return Path(__file__).resolve().parents[1] / "config" / "jira_routing.yaml"


def project_key_for_product(product: str, path: Optional[Path] = None) -> str:
    rules_path = path or Path(os.environ.get("JIRA_ROUTING_PATH", str(_default_path())))
    default_key = os.environ.get("JIRA_PROJECT_KEY", "EAR")
    if not rules_path.is_file():
        return default_key
    raw = yaml.safe_load(rules_path.read_text()) or []
    for entry in raw:
        match = entry.get("match", {})
        pattern = str(match.get("product", "*"))
        if fnmatch.fnmatch(product, pattern):
            return str(entry.get("project_key", default_key))
    return default_key
