from portal_shared.config import Settings
from portal_shared.llm import resolve_llm_provider
from portal_shared.llm.prompts import parse_diagnostic_json


def test_resolve_llm_provider_ollama():
    s = Settings(llm_provider="ollama", bedrock_enabled=False)
    assert resolve_llm_provider(s) == "ollama"


def test_resolve_llm_provider_bedrock_legacy_flag():
    s = Settings(llm_provider="template", bedrock_enabled=True)
    assert resolve_llm_provider(s) == "bedrock"


def test_parse_diagnostic_json_strips_markdown_fence():
    raw = '```json\n{"hypotheses": [], "customer_message": "ok", "safe_to_auto_collect": true}\n```'
    data = parse_diagnostic_json(raw)
    assert data["customer_message"] == "ok"
