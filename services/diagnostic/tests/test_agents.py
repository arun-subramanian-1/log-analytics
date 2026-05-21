import pytest

from portal_shared.agents.base import AgentContext

from app.agents.triage_agent import TriageAgent


@pytest.mark.asyncio
async def test_triage_agent_routes_auth_errors():
    from portal_shared.config import get_settings

    settings = get_settings()
    ctx = AgentContext(
        case_id="c1",
        tenant_id="t1",
        error_code="AUTH_TIMEOUT",
        module="AuthService",
        signature_summary="AUTH_TIMEOUT:AuthService:timeout",
    )
    agent = TriageAgent(settings)
    result = await agent.run(ctx)
    assert result.success
    assert result.output["route"] == "identity_investigation"
    assert result.output["urgency"] == "high"
