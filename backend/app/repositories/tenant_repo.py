"""Data access repository for tenant accounts."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import Tenant


class TenantRepository:
    """CRUD operations for Tenant records."""

    async def get_by_email(self, session: AsyncSession, email: str) -> Tenant | None:
        stmt = select(Tenant).where(Tenant.email == email.lower().strip())
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_id(self, session: AsyncSession, tenant_id: UUID) -> Tenant | None:
        stmt = select(Tenant).where(Tenant.id == tenant_id)
        result = await session.execute(stmt)
        return result.scalar_one_or_none()

    async def create(
        self,
        session: AsyncSession,
        email: str,
        password_hash: str,
        default_role: str = "user",
    ) -> Tenant:
        tenant = Tenant(
            email=email.lower().strip(),
            password_hash=password_hash,
            default_role=default_role,
        )
        session.add(tenant)
        await session.commit()
        await session.refresh(tenant)
        return tenant
