from unittest.mock import AsyncMock

import pytest

from app.repositories.case_repository import CaseRepository


@pytest.mark.asyncio
async def test_create_case_adds_tenant_and_flushes() -> None:
    session = AsyncMock()
    repo = CaseRepository(session, "tenant-acme")
    case = await repo.create(title="VPN disconnects", app_version="1.4.2+4821", priority=2)
    assert case.tenant_id == "tenant-acme"
    assert case.title == "VPN disconnects"
    assert case.app_version == "1.4.2+4821"
    assert case.priority == 2
    session.add.assert_called_once()
    session.flush.assert_awaited_once()
