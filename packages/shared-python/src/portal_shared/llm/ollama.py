"""Ollama local LLM — drop-in bridge for Bedrock in development."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from portal_shared.config import Settings
from portal_shared.llm.fallback import fallback_diagnostic
from portal_shared.llm.prompts import build_diagnostic_prompt, parse_diagnostic_json
from portal_shared.models import EvidenceItem

logger = logging.getLogger(__name__)


def invoke_ollama_diagnostic(
    settings: Settings,
    case_id: str,
    signature_summary: str,
    evidence_templates: list[EvidenceItem],
    similar_cases: list[str],
) -> dict[str, Any]:
    prompt = build_diagnostic_prompt(
        case_id, signature_summary, evidence_templates, similar_cases
    )
    url = f"{settings.ollama_base_url.rstrip('/')}/api/chat"
    payload = {
        "model": settings.ollama_model,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "format": "json",
    }
    try:
        with httpx.Client(timeout=settings.ollama_timeout_seconds) as client:
            resp = client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            text = data.get("message", {}).get("content", "{}")
            return parse_diagnostic_json(text)
    except Exception as exc:
        logger.warning("Ollama invoke failed, using template fallback: %s", exc)
        return fallback_diagnostic(signature_summary, evidence_templates)
