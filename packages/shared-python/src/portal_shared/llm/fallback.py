"""Template fallback when LLM is disabled or unreachable."""

from __future__ import annotations

from typing import Any

from portal_shared.models import EvidenceItem


def fallback_diagnostic(
    signature_summary: str,
    evidence_templates: list[EvidenceItem],
) -> dict[str, Any]:
    return {
        "hypotheses": [
            {
                "id": "H1",
                "summary": f"Unknown failure pattern: {signature_summary[:200]}",
                "confidence": 0.55,
            }
        ],
        "missing_evidence": [e.model_dump() for e in evidence_templates],
        "customer_message": (
            "We need additional diagnostic data to identify the root cause. "
            "The agent will collect approved artifacts automatically."
        ),
        "safe_to_auto_collect": True,
    }
