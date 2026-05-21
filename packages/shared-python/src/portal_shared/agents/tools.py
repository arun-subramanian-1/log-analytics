"""Agent tools — callable capabilities (KB, playbooks) used during reasoning."""

from __future__ import annotations

from typing import Any, Optional

import httpx

from portal_shared.config import Settings


class AgentToolkit:
    """Tool registry for agents (ReAct-style external lookups)."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    async def match_playbook(
        self,
        *,
        error_code: Optional[str] = None,
        module: Optional[str] = None,
        signature_hash: Optional[str] = None,
    ) -> Optional[dict[str, Any]]:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self._settings.knowledge_base_url}/api/v1/playbooks/match",
                params={
                    "error_code": error_code,
                    "module": module,
                    "signature_hash": signature_hash,
                },
            )
            if resp.status_code == 200 and resp.text and resp.text != "null":
                return resp.json()
        return None

    async def fetch_evidence_templates(self, error_code: Optional[str] = None) -> list[dict[str, Any]]:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self._settings.knowledge_base_url}/api/v1/evidence-templates",
                params={"error_code": error_code} if error_code else None,
            )
            if resp.status_code == 200:
                return resp.json()
        return []

    async def fetch_playbooks(self) -> list[dict[str, Any]]:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{self._settings.knowledge_base_url}/api/v1/playbooks")
            if resp.status_code == 200:
                return resp.json()
        return []
