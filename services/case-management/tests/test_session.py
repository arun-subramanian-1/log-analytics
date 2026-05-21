from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.db.session import get_db


@pytest.mark.asyncio
async def test_get_db_sets_tenant_config() -> None:
    mock_session = AsyncMock()
    mock_session.execute = AsyncMock()

    mock_cm = MagicMock()
    mock_cm.__aenter__ = AsyncMock(return_value=mock_session)
    mock_cm.__aexit__ = AsyncMock(return_value=None)

    with patch("app.db.session.SessionLocal", return_value=mock_cm):
        gen = get_db("tenant-abc")
        session = await gen.__anext__()
        assert session is mock_session
        mock_session.execute.assert_awaited_once()
        await gen.aclose()
