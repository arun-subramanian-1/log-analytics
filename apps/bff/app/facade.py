"""Facade pattern: single entry point orchestrating backend microservices for the UI."""

from __future__ import annotations

from typing import Any, Optional

import httpx

from app.log_preview import fetch_log_excerpt
from app.timeline import query_case_timeline
from portal_shared.auth import TokenClaims
from portal_shared.config import Settings


class PortalFacade:
    """
    BFF Facade — hides service topology from the React app.
    Aggregates auth, cases, ingestion, KB, diagnostic, and SSE notification.
    """

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def _attach_log_excerpts(self, detail: dict[str, Any]) -> None:
        for batch in detail.get("log_batches") or []:
            uri = batch.get("s3_uri")
            if uri:
                batch["log_excerpt"] = fetch_log_excerpt(self._settings, uri)

    async def login(self, username: str, password: str, tenant_id: str) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self._settings.auth_adapter_url}/api/v1/auth/login",
                json={"username": username, "password": password, "tenant_id": tenant_id},
            )
            resp.raise_for_status()
            return resp.json()

    async def oidc_config(self) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{self._settings.auth_adapter_url}/api/v1/auth/oidc-config")
            return resp.json()

    async def list_cases(
        self,
        user: TokenClaims,
        *,
        status: Optional[str] = None,
        product: Optional[str] = None,
        error_id: Optional[str] = None,
    ) -> list[dict]:
        params: dict[str, str | int] = {}
        if status:
            params["status"] = status
        if product:
            params["product"] = product
        if error_id:
            params["error_id"] = error_id
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self._settings.case_management_url}/api/v1/cases",
                params=params or None,
                headers={"X-Tenant-ID": user.tenant_id, "X-User-ID": user.sub},
            )
            resp.raise_for_status()
            return resp.json()

    async def create_case(self, user: TokenClaims, title: str, app_version: Optional[str]) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self._settings.case_management_url}/api/v1/cases",
                json={"title": title, "app_version": app_version},
                headers={"X-Tenant-ID": user.tenant_id, "X-User-ID": user.sub},
            )
            resp.raise_for_status()
            return resp.json()

    async def get_case(self, user: TokenClaims, case_id: str) -> dict[str, Any]:
        headers = {"X-Tenant-ID": user.tenant_id}
        async with httpx.AsyncClient() as client:
            detail_resp = await client.get(
                f"{self._settings.case_management_url}/api/v1/cases/{case_id}/detail",
                headers=headers,
            )
            if detail_resp.status_code == 200:
                detail = detail_resp.json()
                collections_resp = await client.get(
                    f"{self._settings.case_management_url}/api/v1/cases/{case_id}/collection-requests",
                    headers=headers,
                )
                collections = (
                    collections_resp.json() if collections_resp.status_code == 200 else []
                )
                merged = {**detail, "collection_requests": collections}
                timeline = query_case_timeline(
                    self._settings, tenant_id=user.tenant_id, case_id=case_id
                )
                merged["timeline"] = timeline["events"]
                merged["correlation_summary"] = timeline["correlation_summary"]
                self._attach_log_excerpts(merged)
                return merged

            case_resp = await client.get(
                f"{self._settings.case_management_url}/api/v1/cases/{case_id}",
                headers=headers,
            )
            case_resp.raise_for_status()
            collections_resp = await client.get(
                f"{self._settings.case_management_url}/api/v1/cases/{case_id}/collection-requests",
                headers=headers,
            )
            collections = collections_resp.json() if collections_resp.status_code == 200 else []
        return {**case_resp.json(), "collection_requests": collections}

    async def upload_logs(
        self, user: TokenClaims, case_id: str, filename: str, content: bytes, content_type: str, log_type: str
    ) -> dict:
        async with httpx.AsyncClient(timeout=60.0) as client:
            files = {"file": (filename, content, content_type)}
            data = {"case_id": case_id, "log_type": log_type}
            resp = await client.post(
                f"{self._settings.ingestion_url}/api/v1/batches/upload",
                files=files,
                data=data,
                headers={"X-Tenant-ID": user.tenant_id},
            )
            resp.raise_for_status()
            return resp.json()

    async def list_devices(self, user: TokenClaims) -> list[dict]:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self._settings.case_management_url}/api/v1/devices",
                headers={"X-Tenant-ID": user.tenant_id},
            )
            resp.raise_for_status()
            return resp.json()

    async def list_device_events(self, user: TokenClaims, limit: int = 100) -> list[dict]:
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self._settings.case_management_url}/api/v1/device-events",
                headers={"X-Tenant-ID": user.tenant_id},
                params={"limit": limit},
            )
            resp.raise_for_status()
            return resp.json()

    async def list_playbooks(self) -> list[dict]:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{self._settings.knowledge_base_url}/api/v1/playbooks")
            resp.raise_for_status()
            return resp.json()

    async def diagnose(
        self, user: TokenClaims, case_id: str, error_code: Optional[str], module: Optional[str]
    ) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self._settings.diagnostic_url}/api/v1/agent/workflow",
                json={
                    "case_id": case_id,
                    "tenant_id": user.tenant_id,
                    "error_code": error_code,
                    "module": module,
                },
            )
            resp.raise_for_status()
            return resp.json()

    async def ask_agent(
        self,
        user: TokenClaims,
        case_id: str,
        question: str,
        error_code: Optional[str] = None,
        module: Optional[str] = None,
    ) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self._settings.diagnostic_url}/api/v1/agent/ask",
                json={
                    "case_id": case_id,
                    "tenant_id": user.tenant_id,
                    "question": question,
                    "error_code": error_code,
                    "module": module,
                },
            )
            resp.raise_for_status()
            return resp.json()

    def notification_sse_url(self, case_id: str, tenant_id: str) -> str:
        return f"{self._settings.notification_url}/api/v1/cases/{case_id}/events?tenant_id={tenant_id}"
