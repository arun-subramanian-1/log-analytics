from fastapi import FastAPI, Query
from pydantic import BaseModel, Field

from portal_shared.config import get_settings
from portal_shared.models import DiagnosticResult
from portal_shared.observability import instrument_fastapi, setup_observability

from app.agents import AnalystCopilotAgent, DiagnosticAgentOrchestrator
from app.agents.triage_agent import TriageAgent
from portal_shared.agents.base import AgentContext

settings = get_settings()
setup_observability(settings)
app = FastAPI(title="Diagnostic Service", version="0.1.0")
instrument_fastapi(app, settings)


@app.get("/health")
async def health() -> dict[str, str]:
    from portal_shared.llm import resolve_llm_provider

    return {
        "status": "ok",
        "service": "diagnostic",
        "agents_enabled": str(settings.agents_enabled),
        "llm_provider": resolve_llm_provider(settings),
        "ollama_base_url": settings.ollama_base_url,
        "aws_endpoint_url": settings.aws_endpoint_url or "",
    }


class AgentAskRequest(BaseModel):
    question: str = Field(..., min_length=3)
    case_id: str
    tenant_id: str
    error_code: str | None = None
    module: str | None = None


class AgentAskResponse(BaseModel):
    answer: str
    agent: str = "analyst_copilot"
    case_id: str


class AgentWorkflowRequest(BaseModel):
    case_id: str
    tenant_id: str
    device_id: str = "demo-device"
    error_code: str | None = None
    module: str | None = None
    signature_hash: str | None = None


@app.post("/api/v1/agent/workflow", response_model=DiagnosticResult)
async def run_agent_workflow(body: AgentWorkflowRequest) -> DiagnosticResult:
    """Synchronously run triage → root cause → collection agents (demo / support tooling)."""
    ctx = AgentContext(
        case_id=body.case_id,
        tenant_id=body.tenant_id,
        device_id=body.device_id,
        error_code=body.error_code,
        module=body.module,
        signature_hash=body.signature_hash,
        signature_summary=f"{body.error_code}:{body.module}:workflow",
    )
    orchestrator = DiagnosticAgentOrchestrator(settings)
    result = await orchestrator.run(ctx)
    await orchestrator.apply_side_effects(result)
    await orchestrator.publish_completed(result)
    if not result.diagnostic:
        raise ValueError("Agent workflow produced no diagnostic result")
    return result.diagnostic


@app.post("/api/v1/agent/ask", response_model=AgentAskResponse)
async def ask_analyst_copilot(body: AgentAskRequest) -> AgentAskResponse:
    """Analyst copilot — natural-language Q&A over case + KB tools."""
    ctx = AgentContext(
        case_id=body.case_id,
        tenant_id=body.tenant_id,
        error_code=body.error_code,
        module=body.module,
        signature_summary=f"{body.error_code}:{body.module}",
    )
    await TriageAgent(settings).run(ctx)

    copilot = AnalystCopilotAgent(settings, question=body.question)
    step = await copilot.run(ctx)
    return AgentAskResponse(
        answer=step.output.get("answer", step.message),
        case_id=body.case_id,
    )


@app.post("/api/v1/diagnose", response_model=DiagnosticResult)
async def diagnose(
    case_id: str = Query(...),
    tenant_id: str = Query(...),
    device_id: str = Query("demo-device"),
    error_code: str | None = Query(None),
    module: str | None = Query(None),
) -> DiagnosticResult:
    """Legacy endpoint — delegates to multi-agent workflow."""
    body = AgentWorkflowRequest(
        case_id=case_id,
        tenant_id=tenant_id,
        device_id=device_id,
        error_code=error_code,
        module=module,
    )
    return await run_agent_workflow(body)
