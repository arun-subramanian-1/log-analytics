from pathlib import Path

import yaml

from app.jira_routing import project_key_for_product


def test_project_key_from_yaml(tmp_path: Path) -> None:
    path = tmp_path / "routing.yaml"
    path.write_text(
        yaml.dump(
            [
                {"match": {"product": "log-insights"}, "project_key": "INS"},
                {"match": {"product": "*"}, "project_key": "EAR"},
            ]
        )
    )
    assert project_key_for_product("log-insights", path=path) == "INS"
    assert project_key_for_product("other", path=path) == "EAR"


def test_project_key_missing_file_uses_env(monkeypatch) -> None:
    monkeypatch.setenv("JIRA_PROJECT_KEY", "ZZZ")
    assert project_key_for_product("anything", path=Path("/nonexistent/routing.yaml")) == "ZZZ"
