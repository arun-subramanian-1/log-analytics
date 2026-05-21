from datetime import datetime, timedelta
from typing import Any, Optional

from jose import JWTError, jwt
from pydantic import BaseModel

from portal_shared.config import Settings


class TokenClaims(BaseModel):
    sub: str
    tenant_id: str
    roles: list[str] = []
    exp: Optional[datetime] = None


def create_access_token(settings: Settings, claims: TokenClaims, expires_minutes: int = 60) -> str:
    payload: dict[str, Any] = {
        "sub": claims.sub,
        "tenant_id": claims.tenant_id,
        "roles": claims.roles,
        "exp": datetime.utcnow() + timedelta(minutes=expires_minutes),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_token(settings: Settings, token: str) -> TokenClaims:
    try:
        payload = jwt.decode(token, settings.jwt_secret, algorithms=[settings.jwt_algorithm])
        return TokenClaims(
            sub=payload["sub"],
            tenant_id=payload["tenant_id"],
            roles=payload.get("roles", []),
        )
    except JWTError as e:
        raise ValueError("Invalid token") from e
