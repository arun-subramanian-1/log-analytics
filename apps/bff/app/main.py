from typing import Optional

import httpx
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.facade import PortalFacade
from portal_shared.auth import TokenClaims, decode_token
from portal_shared.config import get_settings
from portal_shared.observability import instrument_fastapi, instrument_httpx, setup_observability

settings = get_settings()
setup_observability(settings)
instrument_httpx()
app = FastAPI(title="Log Analytics Portal BFF", version="0.1.0")
instrument_fastapi(app, settings)
facade = PortalFacade(settings)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


async def get_current_user(authorization: Optional[str] = Header(None)) -> TokenClaims:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Not authenticated")
    try:
        return decode_token(settings, authorization[7:])
    except ValueError as e:
        raise HTTPException(401, str(e)) from e


class LoginRequest(BaseModel):
    username: str
    password: str
    tenant_id: str = "default-tenant"


class CreateCaseBody(BaseModel):
    title: str
    app_version: Optional[str] = None


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "bff"}


@app.post("/api/v1/auth/login")
async def login(body: LoginRequest) -> dict:
    return await facade.login(body.username, body.password, body.tenant_id)


@app.get("/api/v1/auth/oidc-config")
async def oidc_config() -> dict:
    return await facade.oidc_config()


@app.get("/api/v1/cases")
async def list_cases(
    status: Optional[str] = None,
    product: Optional[str] = None,
    error_id: Optional[str] = None,
    user: TokenClaims = Depends(get_current_user),
) -> list[dict]:
    return await facade.list_cases(user, status=status, product=product, error_id=error_id)


@app.post("/api/v1/cases")
async def create_case(body: CreateCaseBody, user: TokenClaims = Depends(get_current_user)) -> dict:
    return await facade.create_case(user, body.title, body.app_version)


@app.get("/api/v1/cases/{case_id}")
async def get_case(case_id: str, user: TokenClaims = Depends(get_current_user)) -> dict:
    return await facade.get_case(user, case_id)


@app.post("/api/v1/cases/{case_id}/upload")
async def upload_logs(
    case_id: str,
    file: UploadFile = File(...),
    log_type: str = Form("raw_text"),
    user: TokenClaims = Depends(get_current_user),
) -> dict:
    content = await file.read()
    return await facade.upload_logs(
        user, case_id, file.filename or "upload.log", content, file.content_type or "text/plain", log_type
    )


@app.get("/api/v1/cases/{case_id}/events")
async def case_events(
    case_id: str,
    token: Optional[str] = None,
    authorization: Optional[str] = Header(None),
) -> StreamingResponse:
    if token:
        user = decode_token(settings, token)
    elif authorization and authorization.startswith("Bearer "):
        user = decode_token(settings, authorization[7:])
    else:
        raise HTTPException(401, "Not authenticated")

    async def proxy():
        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream("GET", facade.notification_sse_url(case_id, user.tenant_id)) as resp:
                async for chunk in resp.aiter_bytes():
                    yield chunk

    return StreamingResponse(proxy(), media_type="text/event-stream")


@app.get("/api/v1/devices")
async def list_devices(user: TokenClaims = Depends(get_current_user)) -> list[dict]:
    return await facade.list_devices(user)


@app.get("/api/v1/device-events")
async def list_device_events(
    user: TokenClaims = Depends(get_current_user),
    limit: int = 100,
) -> list[dict]:
    return await facade.list_device_events(user, limit=limit)


@app.get("/api/v1/playbooks")
async def list_playbooks(user: TokenClaims = Depends(get_current_user)) -> list[dict]:
    return await facade.list_playbooks()


@app.post("/api/v1/diagnose/{case_id}")
async def trigger_diagnose(
    case_id: str,
    error_code: Optional[str] = None,
    module: Optional[str] = None,
    user: TokenClaims = Depends(get_current_user),
) -> dict:
    return await facade.diagnose(user, case_id, error_code, module)


class AgentAskBody(BaseModel):
    question: str


@app.post("/api/v1/cases/{case_id}/ask")
async def ask_case_agent(
    case_id: str,
    body: AgentAskBody,
    error_code: Optional[str] = None,
    module: Optional[str] = None,
    user: TokenClaims = Depends(get_current_user),
) -> dict:
    return await facade.ask_agent(user, case_id, body.question, error_code, module)
