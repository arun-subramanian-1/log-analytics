"""Repository pattern: persistence boundary for Case aggregate."""

from __future__ import annotations

import uuid
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Case, ErrorCaseMapping
from portal_shared.models import CaseStatus


class CaseRepository:
    def __init__(self, session: AsyncSession, tenant_id: str) -> None:
        self._session = session
        self._tenant_id = tenant_id

    async def create(
        self,
        *,
        title: str,
        device_id: Optional[str] = None,
        app_version: Optional[str] = None,
        priority: int = 3,
    ) -> Case:
        case = Case(
            id=str(uuid.uuid4()),
            tenant_id=self._tenant_id,
            device_id=device_id,
            title=title,
            status=CaseStatus.OPEN.value,
            app_version=app_version,
            priority=priority,
        )
        self._session.add(case)
        await self._session.flush()
        return case

    async def list(
        self,
        *,
        status: Optional[str] = None,
        product: Optional[str] = None,
        error_id: Optional[str] = None,
        limit: int = 50,
    ) -> list[Case]:
        q = select(Case).order_by(Case.updated_at.desc()).limit(limit)
        if status:
            q = q.where(Case.status == status)
        if product or error_id:
            q = q.join(
                ErrorCaseMapping,
                ErrorCaseMapping.case_id == Case.id,
            ).where(ErrorCaseMapping.tenant_id == self._tenant_id)
            if product:
                q = q.where(ErrorCaseMapping.product == product)
            if error_id:
                q = q.where(ErrorCaseMapping.error_id == error_id)
        result = await self._session.execute(q)
        return list(result.scalars().unique().all())

    async def get(self, case_id: str) -> Optional[Case]:
        result = await self._session.execute(select(Case).where(Case.id == case_id))
        return result.scalar_one_or_none()

    async def find_or_create_for_error(
        self,
        *,
        product: str,
        error_id: str,
        app_version: Optional[str] = None,
    ) -> tuple[Case, bool]:
        """Return (case, created). One case per (tenant, product, error_id)."""
        mapping_q = await self._session.execute(
            select(ErrorCaseMapping).where(
                ErrorCaseMapping.tenant_id == self._tenant_id,
                ErrorCaseMapping.product == product,
                ErrorCaseMapping.error_id == error_id,
            )
        )
        existing_mapping = mapping_q.scalar_one_or_none()
        if existing_mapping:
            case = await self.get(existing_mapping.case_id)
            if case:
                return case, False

        case = await self.create(
            title=f"{product}:{error_id}",
            app_version=app_version,
            priority=3,
        )
        self._session.add(
            ErrorCaseMapping(
                id=str(uuid.uuid4()),
                tenant_id=self._tenant_id,
                product=product,
                error_id=error_id,
                case_id=case.id,
            )
        )
        await self._session.flush()
        return case, True
