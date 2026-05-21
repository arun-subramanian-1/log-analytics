from app import bedrock_client


def test_bedrock_shim_exports() -> None:
    assert bedrock_client.invoke_diagnostic_llm is not None
    assert bedrock_client._fallback_diagnostic is not None
