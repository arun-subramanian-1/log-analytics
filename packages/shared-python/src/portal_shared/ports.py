"""Port interfaces (hexagonal / adapter targets) shared across services."""

from __future__ import annotations

from typing import Optional, Protocol

from portal_shared.models import Playbook


class PlaybookStorePort(Protocol):
    """Outbound port: known-issue playbooks (file, DB, or CMS adapter)."""

    def list_playbooks(self) -> list[Playbook]: ...

    def match_playbook(
        self,
        *,
        error_code: Optional[str] = None,
        module: Optional[str] = None,
        signature_hash: Optional[str] = None,
        error_id: Optional[str] = None,
    ) -> Optional[Playbook]: ...
