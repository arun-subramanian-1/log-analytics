from unittest.mock import AsyncMock, MagicMock

import pytest

from app.repositories.case_repository import CaseRepository


@pytest.mark.asyncio
async def test_repository_list_with_status_filter() -> None:
    session = AsyncMock()
    case = MagicMock()
    result = MagicMock()
    result.scalars.return_value.unique.return_value.all.return_value = [case]
    session.execute = AsyncMock(return_value=result)

    repo = CaseRepository(session, "tenant-1")
    cases = await repo.list(status="open", limit=10)
    assert cases == [case]
    session.execute.assert_awaited_once()


@pytest.mark.asyncio
async def test_repository_get_returns_case() -> None:
    session = AsyncMock()
    case = MagicMock()
    result = MagicMock()
    result.scalar_one_or_none.return_value = case
    session.execute = AsyncMock(return_value=result)

    repo = CaseRepository(session, "tenant-1")
    assert await repo.get("case-1") is case
