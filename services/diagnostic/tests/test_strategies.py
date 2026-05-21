from unittest.mock import patch

from portal_shared.config import Settings
from portal_shared.models import EvidenceItem, EvidenceType

from app.strategies import DiagnosticStrategyFactory, LlmDiagnosticStrategy, TemplateFallbackStrategy


def test_factory_template_vs_llm() -> None:
    assert isinstance(DiagnosticStrategyFactory.create(Settings(llm_provider="template")), TemplateFallbackStrategy)
    assert isinstance(DiagnosticStrategyFactory.create(Settings(llm_provider="ollama")), LlmDiagnosticStrategy)


def test_strategies_delegate() -> None:
    templates = [
        EvidenceItem(
            type=EvidenceType.LOG,
            channel="Application",
            provider="App",
            hours=1,
            reason="logs",
        )
    ]
    settings = Settings(llm_provider="template")
    out = TemplateFallbackStrategy().analyze(settings, "c1", "sig", templates, [])
    assert out["hypotheses"]

    with patch("app.strategies.invoke_diagnostic_llm", return_value={"hypotheses": []}) as mock_llm:
        LlmDiagnosticStrategy().analyze(settings, "c1", "sig", templates, [])
        mock_llm.assert_called_once()
