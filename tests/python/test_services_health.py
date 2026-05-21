from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from tests.python.import_helpers import REPO_ROOT, import_app

SERVICES = [
    ("ingestion", "app.main", "ingestion"),
    ("case-management", "app.main", "case-management"),
    ("knowledge-base", "app.main", "knowledge-base"),
    ("auth-adapter", "app.main", "auth-adapter"),
    ("notification", "app.main", "notification"),
    ("diagnostic", "app.main", "diagnostic"),
    ("resolution", "app.api", "resolution"),
]


@pytest.mark.parametrize("folder,module,service_name", SERVICES)
def test_service_health(folder: str, module: str, service_name: str) -> None:
    service_dir = REPO_ROOT / "services" / folder
    if service_name == "ingestion":
        mock_cls = MagicMock()
        instance = AsyncMock()
        instance.start = AsyncMock()
        instance.stop = AsyncMock()
        mock_cls.return_value = instance
        with patch("portal_shared.kafka_client.KafkaProducerClient", mock_cls):
            app = import_app(service_dir, module)
            with TestClient(app) as client:
                resp = client.get("/health")
    else:
        app = import_app(service_dir, module)
        with TestClient(app) as client:
            resp = client.get("/health")

    assert resp.status_code == 200
    assert resp.json()["service"] == service_name


def test_bff_health() -> None:
    app = import_app(REPO_ROOT / "apps" / "bff", "app.main")
    with TestClient(app) as client:
        resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["service"] == "bff"
