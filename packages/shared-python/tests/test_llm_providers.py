import json
from unittest.mock import MagicMock, patch

import httpx
import pytest

from portal_shared.config import Settings
from portal_shared.llm.bedrock import _bedrock_client, invoke_bedrock_diagnostic
from portal_shared.llm.client import invoke_diagnostic_llm, resolve_llm_provider
from portal_shared.llm.fallback import fallback_diagnostic
from portal_shared.llm.ollama import invoke_ollama_diagnostic
from portal_shared.llm.prompts import build_diagnostic_prompt, parse_diagnostic_json
from portal_shared.models import EvidenceItem


def test_resolve_llm_provider_variants() -> None:
    assert resolve_llm_provider(Settings(llm_provider="ollama")) == "ollama"
    assert resolve_llm_provider(Settings(llm_provider="bedrock")) == "bedrock"
    assert resolve_llm_provider(Settings(llm_provider="template", bedrock_enabled=True)) == "bedrock"
    assert resolve_llm_provider(Settings(llm_provider="template", bedrock_enabled=False)) == "template"


def test_fallback_diagnostic() -> None:
    from portal_shared.models import EvidenceType

    templates = [
        EvidenceItem(
            type=EvidenceType.LOG,
            channel="Application",
            provider="App",
            hours=1,
            reason="logs",
        )
    ]
    result = fallback_diagnostic("AUTH_TIMEOUT:Auth:timeout", templates)
    assert result["hypotheses"]
    assert result["safe_to_auto_collect"] is True


def test_parse_diagnostic_json_and_prompt() -> None:
    raw = '{"hypotheses": [{"id": "h1", "summary": "x", "confidence": 0.5}], "missing_evidence": [], "safe_to_auto_collect": true, "customer_message": "hi"}'
    parsed = parse_diagnostic_json(raw)
    assert parsed["hypotheses"][0]["id"] == "h1"
    prompt = build_diagnostic_prompt("c1", "sig", [], ["none"])
    assert "c1" in prompt


def test_invoke_ollama_success_and_fallback() -> None:
    settings = Settings(llm_provider="ollama")
    templates: list[EvidenceItem] = []
    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {
        "message": {
            "content": '{"hypotheses": [{"id": "h1", "summary": "s", "confidence": 0.5}], "missing_evidence": [], "safe_to_auto_collect": true, "customer_message": "ok"}'
        }
    }
    with patch("httpx.Client") as cls:
        cls.return_value.__enter__.return_value.post.return_value = mock_resp
        result = invoke_ollama_diagnostic(settings, "c1", "sig", templates, [])
    assert result["hypotheses"]

    with patch("httpx.Client", side_effect=httpx.HTTPError("down")):
        fallback = invoke_ollama_diagnostic(settings, "c1", "sig", templates, [])
    assert fallback["hypotheses"]


def test_invoke_bedrock_success_and_fallback() -> None:
    settings = Settings(llm_provider="bedrock", bedrock_endpoint_url="http://localhost:4566")
    templates: list[EvidenceItem] = []
    body = MagicMock()
    body.read.return_value = json.dumps(
        {"content": [{"text": '{"hypotheses": [{"id": "h1", "summary": "s", "confidence": 0.5}], "missing_evidence": [], "safe_to_auto_collect": true, "customer_message": "ok"}'}]}
    ).encode()
    mock_client = MagicMock()
    mock_client.invoke_model.return_value = {"body": body}

    with patch("portal_shared.llm.bedrock._bedrock_client", return_value=mock_client):
        result = invoke_bedrock_diagnostic(settings, "c1", "sig", templates, [])
    assert result["hypotheses"]

    mock_client.invoke_model.side_effect = RuntimeError("fail")
    with patch("portal_shared.llm.bedrock._bedrock_client", return_value=mock_client):
        result = invoke_bedrock_diagnostic(settings, "c1", "sig", templates, [])
    assert result["hypotheses"]

    client = _bedrock_client(Settings(bedrock_endpoint_url="http://local"))
    assert client is not None


def test_invoke_diagnostic_llm_routes() -> None:
    templates: list[EvidenceItem] = []
    with patch("portal_shared.llm.client.invoke_ollama_diagnostic", return_value={"provider": "ollama"}) as ollama:
        assert invoke_diagnostic_llm(Settings(llm_provider="ollama"), "c", "s", templates, [])["provider"] == "ollama"
        ollama.assert_called_once()
    with patch("portal_shared.llm.client.invoke_bedrock_diagnostic", return_value={"provider": "bedrock"}) as bedrock:
        assert invoke_diagnostic_llm(Settings(llm_provider="bedrock"), "c", "s", templates, [])["provider"] == "bedrock"
        bedrock.assert_called_once()
    result = invoke_diagnostic_llm(Settings(llm_provider="template"), "c", "sig", templates, [])
    assert result["hypotheses"]
