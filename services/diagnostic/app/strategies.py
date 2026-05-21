"""Strategy pattern: LLM (Ollama / Bedrock) vs deterministic template diagnostic."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from portal_shared.config import Settings
from portal_shared.llm import fallback_diagnostic, invoke_diagnostic_llm, resolve_llm_provider
from portal_shared.models import EvidenceItem


class DiagnosticStrategy(ABC):
    @abstractmethod
    def analyze(
        self,
        settings: Settings,
        case_id: str,
        signature_summary: str,
        evidence_templates: list[EvidenceItem],
        similar_cases: list[str],
    ) -> dict[str, Any]: ...


class LlmDiagnosticStrategy(DiagnosticStrategy):
    """Uses configured LLM provider (Ollama locally, Bedrock in AWS)."""

    def analyze(
        self,
        settings: Settings,
        case_id: str,
        signature_summary: str,
        evidence_templates: list[EvidenceItem],
        similar_cases: list[str],
    ) -> dict[str, Any]:
        return invoke_diagnostic_llm(
            settings, case_id, signature_summary, evidence_templates, similar_cases
        )


# Alias for docs / older references
BedrockDiagnosticStrategy = LlmDiagnosticStrategy


class TemplateFallbackStrategy(DiagnosticStrategy):
    def analyze(
        self,
        settings: Settings,
        case_id: str,
        signature_summary: str,
        evidence_templates: list[EvidenceItem],
        similar_cases: list[str],
    ) -> dict[str, Any]:
        return fallback_diagnostic(signature_summary, evidence_templates)


class DiagnosticStrategyFactory:
    """Factory: pick strategy from LLM_PROVIDER (rule-first, AI-second)."""

    @staticmethod
    def create(settings: Settings) -> DiagnosticStrategy:
        if resolve_llm_provider(settings) != "template":
            return LlmDiagnosticStrategy()
        return TemplateFallbackStrategy()
