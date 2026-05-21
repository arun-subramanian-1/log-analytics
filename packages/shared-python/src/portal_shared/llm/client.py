"""Unified LLM entry — same API for template, Ollama (local), and Bedrock (AWS)."""

from __future__ import annotations

from typing import Any, Literal

from portal_shared.config import Settings
from portal_shared.llm.bedrock import invoke_bedrock_diagnostic
from portal_shared.llm.fallback import fallback_diagnostic
from portal_shared.llm.ollama import invoke_ollama_diagnostic
from portal_shared.models import EvidenceItem

LlmProvider = Literal["template", "ollama", "bedrock"]


def resolve_llm_provider(settings: Settings) -> LlmProvider:
    """
    Resolve active provider.

    - Explicit ``LLM_PROVIDER`` wins.
    - Legacy ``BEDROCK_ENABLED=true`` maps to ``bedrock`` unless provider is ``ollama``.
    - Local default in ``.env.example`` is ``ollama`` (no AWS account required).
    """
    explicit = (settings.llm_provider or "template").lower()
    if explicit in ("ollama", "bedrock"):
        return explicit  # type: ignore[return-value]
    if settings.bedrock_enabled:
        return "bedrock"
    return "template"


def invoke_diagnostic_llm(
    settings: Settings,
    case_id: str,
    signature_summary: str,
    evidence_templates: list[EvidenceItem],
    similar_cases: list[str],
) -> dict[str, Any]:
    """
    Invoke diagnostic LLM — provider selected by settings.

    | LLM_PROVIDER | Backend |
    |--------------|---------|
    | template | Rule-based JSON (no model) |
    | ollama | Local Ollama HTTP API |
    | bedrock | AWS Bedrock Runtime |
    """
    provider = resolve_llm_provider(settings)
    if provider == "ollama":
        return invoke_ollama_diagnostic(
            settings, case_id, signature_summary, evidence_templates, similar_cases
        )
    if provider == "bedrock":
        return invoke_bedrock_diagnostic(
            settings, case_id, signature_summary, evidence_templates, similar_cases
        )
    return fallback_diagnostic(signature_summary, evidence_templates)
