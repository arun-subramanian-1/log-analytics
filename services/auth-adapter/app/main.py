from typing import Optional

from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel

from portal_shared.auth import TokenClaims, create_access_token, decode_token
from portal_shared.config import get_settings
from portal_shared.observability import instrument_fastapi, setup_observability

settings = get_settings()
setup_observability(settings)
app = FastAPI(title="Auth Adapter Service", version="0.1.0")
instrument_fastapi(app, settings)


class LoginRequest(BaseModel):
    username: str
    password: str
    tenant_id: str = "default-tenant"


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    tenant_id: str
    roles: list[str]


class OIDCConfig(BaseModel):
    issuer: Optional[str]
    client_id: Optional[str]
    enabled: bool


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok", "service": "auth-adapter"}


@app.get("/api/v1/auth/oidc-config", response_model=OIDCConfig)
async def oidc_config() -> OIDCConfig:
    return OIDCConfig(
        issuer=settings.oidc_issuer,
        client_id=settings.oidc_client_id,
        enabled=bool(settings.oidc_issuer),
    )


@app.post("/api/v1/auth/login", response_model=TokenResponse)
async def login(body: LoginRequest) -> TokenResponse:
    # Dev login — production uses OIDC code exchange
    roles = ["support"]
    if body.username == "admin":
        roles.append("kb_admin")
    if body.username == "customer":
        roles = ["customer"]
    claims = TokenClaims(sub=body.username, tenant_id=body.tenant_id, roles=roles)
    token = create_access_token(settings, claims)
    return TokenResponse(access_token=token, tenant_id=body.tenant_id, roles=roles)


@app.post("/api/v1/auth/validate")
async def validate_token(authorization: str = Header()) -> dict:
    if not authorization.startswith("Bearer "):
        raise HTTPException(401, "Invalid authorization header")
    token = authorization[7:]
    claims = decode_token(settings, token)
    return claims.model_dump()
