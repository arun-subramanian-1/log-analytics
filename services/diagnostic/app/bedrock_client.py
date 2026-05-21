"""
Backward-compatible shim — diagnostic code may import from here.

Implementation: ``portal_shared.llm`` (Ollama / Bedrock / template).
"""

from portal_shared.llm import fallback_diagnostic as _fallback_diagnostic
from portal_shared.llm import invoke_diagnostic_llm

__all__ = ["invoke_diagnostic_llm", "_fallback_diagnostic"]
