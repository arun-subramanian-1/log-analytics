import json
from pathlib import Path

from app.adapters.json_playbook_store import JsonFilePlaybookStore


def test_match_playbook_by_error_code(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "playbooks.json").write_text(
        json.dumps(
            [
                {
                    "playbook_id": "pb-1",
                    "error_codes": ["AUTH_TIMEOUT"],
                    "modules": ["AuthService"],
                    "title": "Auth timeout",
                    "root_cause": "Token expired",
                    "steps": [{"order": 1, "title": "Refresh", "description": "Re-login"}],
                }
            ]
        )
    )
    store = JsonFilePlaybookStore(data_dir)
    store.load()
    match = store.match_playbook(error_code="AUTH_TIMEOUT", module="AuthService")
    assert match is not None
    assert match.playbook_id == "pb-1"


def test_match_playbook_by_client_error_id(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "playbooks.json").write_text(
        json.dumps(
            [
                {
                    "playbook_id": "pb-lane-b",
                    "client_error_ids": ["DB_CONN.REFUSED.V1"],
                    "title": "DB refused",
                    "root_cause": "Network",
                    "steps": [{"order": 1, "title": "VPN", "description": "Connect"}],
                }
            ]
        )
    )
    store = JsonFilePlaybookStore(data_dir)
    store.load()
    match = store.match_playbook(error_id="DB_CONN.REFUSED.V1")
    assert match is not None
    assert match.playbook_id == "pb-lane-b"


def test_match_playbook_returns_none_when_no_hit(tmp_path: Path) -> None:
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    (data_dir / "playbooks.json").write_text("[]")
    store = JsonFilePlaybookStore(data_dir)
    store.load()
    assert store.match_playbook(error_code="UNKNOWN") is None


def test_seeded_user_reported_playbooks_are_available() -> None:
    """The packaged KB ships catch-all + symptom playbooks so user-reported
    Lane B reports never come back empty even when no exception fired."""
    store = JsonFilePlaybookStore(Path(__file__).resolve().parents[1] / "app" / "data")
    store.load()
    assert store.match_playbook(error_id="user.reported.login_slow") is not None
    assert store.match_playbook(error_id="user.reported.save_failed") is not None
    catch_all = store.match_playbook(error_id="user.reported.other")
    assert catch_all is not None
    assert "user-reported" in catch_all.tags
