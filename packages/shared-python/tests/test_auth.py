import pytest

from portal_shared.auth import TokenClaims, create_access_token, decode_token
from portal_shared.config import Settings


def test_create_and_decode_roundtrip() -> None:
    settings = Settings(jwt_secret="test-secret")
    claims = TokenClaims(sub="user1", tenant_id="tenant-a", roles=["support", "kb_admin"])
    token = create_access_token(settings, claims)
    decoded = decode_token(settings, token)
    assert decoded.sub == "user1"
    assert decoded.tenant_id == "tenant-a"
    assert "kb_admin" in decoded.roles


def test_decode_invalid_token_raises() -> None:
    settings = Settings(jwt_secret="test-secret")
    with pytest.raises(ValueError, match="Invalid token"):
        decode_token(settings, "not.a.jwt")
