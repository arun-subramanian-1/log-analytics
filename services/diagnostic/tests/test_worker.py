from unittest.mock import AsyncMock, patch

import pytest

from app.worker import handle_diagnostic_trigger


@pytest.mark.asyncio
async def test_handle_diagnostic_trigger() -> None:
    mock_orch = AsyncMock()
    mock_result = AsyncMock()
    mock_orch.run.return_value = mock_result

    with patch("app.worker.DiagnosticAgentOrchestrator", return_value=mock_orch):
        await handle_diagnostic_trigger(
            {"case_id": "c1", "tenant_id": "t1", "signature": {"error_code": "E1"}}
        )

    mock_orch.run.assert_awaited_once()
    mock_orch.apply_side_effects.assert_awaited_once_with(mock_result)
    mock_orch.publish_completed.assert_awaited_once_with(mock_result)
