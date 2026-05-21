"""Shared diagnostic prompts — same JSON contract for Bedrock and Ollama."""

from __future__ import annotations

import json
from typing import Any

from portal_shared.models import EvidenceItem


def build_diagnostic_prompt(
    case_id: str,
    signature_summary: str,
    evidence_templates: list[EvidenceItem],
    similar_cases: list[str],
) -> str:
    return f"""Analyze this enterprise desktop application failure and respond ONLY with valid JSON.

Case ID: {case_id}
Signature: {signature_summary}
Evidence templates available: {json.dumps([e.model_dump() for e in evidence_templates])}
Similar resolved cases: {json.dumps(similar_cases)}

Respond with JSON schema:
{{
  "hypotheses": [{{"id": "H1", "summary": "...", "confidence": 0.0-1.0}}],
  "missing_evidence": [{{"type": "file|log|registry|plist|env|state", "path_glob": "...", "channel": "...", "reason": "...", "priority": 1}}],
  "customer_message": "...",
  "safe_to_auto_collect": true
}}"""


def parse_diagnostic_json(text: str) -> dict[str, Any]:
    """Extract JSON from model output (handles markdown fences)."""
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.split("\n")
        lines = [ln for ln in lines if not ln.strip().startswith("```")]
        stripped = "\n".join(lines).strip()
    return json.loads(stripped)
