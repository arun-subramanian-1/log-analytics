from fastapi import FastAPI, Query

from portal_shared.config import get_settings
from portal_shared.models import Playbook, ResolutionResult
from portal_shared.observability import instrument_fastapi, setup_observability

from app.worker import _match_playbook

settings = get_settings()
setup_observability(settings)
app = FastAPI(title="Resolution Service", version="0.1.0")
instrument_fastapi(app, settings)


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "resolution"}


@app.get("/api/v1/resolve", response_model=ResolutionResult)
async def resolve(
    case_id: str = Query(...),
    error_code: str | None = Query(None),
    module: str | None = Query(None),
    signature_hash: str | None = Query(None),
) -> ResolutionResult:
    playbook, confidence, tier = await _match_playbook(error_code, module, signature_hash)
    return ResolutionResult(
        case_id=case_id,
        playbook=playbook,
        confidence=confidence,
        tier=tier,
        signature_hash=signature_hash,
    )
