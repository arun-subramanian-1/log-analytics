import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

_PATH = Path(__file__).resolve()
sys.path.insert(0, str(_PATH.parents[1]))
sys.path.insert(0, str(_PATH.parents[2]))
import _pytest_env  # noqa: E402,F401


@pytest.fixture
def ingestion_client():
    """TestClient; patches Kafka at app.main so lifespan startup uses the mock."""
    mock_cls = MagicMock()
    producer = AsyncMock()
    producer.start = AsyncMock()
    producer.stop = AsyncMock()
    producer.publish = AsyncMock()
    mock_cls.return_value = producer

    # Must patch where startup() looks up KafkaProducerClient (app.main), not only portal_shared.
    with patch("app.main.KafkaProducerClient", mock_cls):
        import app.main as main
        from app.main import app
        from fastapi.testclient import TestClient

        with TestClient(app) as client:
            yield client, main._producer
        main._producer = None
