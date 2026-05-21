"""Adapter pattern: JSON file backing store implements PlaybookStorePort."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from portal_shared.models import Playbook, PlaybookStep
from portal_shared.ports import PlaybookStorePort


class JsonFilePlaybookStore:
    """Adapter — swap for Postgres/CMS without changing resolution worker."""

    def __init__(self, data_dir: Path) -> None:
        self._data_dir = data_dir
        self._playbooks: list[dict] = []

    def load(self) -> None:
        self._playbooks = json.loads((self._data_dir / "playbooks.json").read_text())

    def list_playbooks(self) -> list[Playbook]:
        return [self._to_playbook(p) for p in self._playbooks]

    def match_playbook(
        self,
        *,
        error_code: Optional[str] = None,
        module: Optional[str] = None,
        signature_hash: Optional[str] = None,
        error_id: Optional[str] = None,
    ) -> Optional[Playbook]:
        for p in self._playbooks:
            if signature_hash and p.get("signature_hash") == signature_hash:
                return self._to_playbook(p)
            if error_id and error_id in p.get("client_error_ids", []):
                return self._to_playbook(p)
            if error_code and error_code in p.get("error_codes", []):
                if not module or module in p.get("modules", []):
                    return self._to_playbook(p)
        return None

    def _to_playbook(self, p: dict) -> Playbook:
        return Playbook(
            playbook_id=p["playbook_id"],
            title=p["title"],
            root_cause=p["root_cause"],
            steps=[PlaybookStep(**s) for s in p["steps"]],
            estimated_minutes=p.get("estimated_minutes", 15),
            tags=p.get("tags", []),
        )


def get_playbook_store(data_dir: Path) -> PlaybookStorePort:
    store = JsonFilePlaybookStore(data_dir)
    store.load()
    return store
