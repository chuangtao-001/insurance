from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from .models import Policy


class PolicyRepository:

    def __init__(self, session: AsyncSession):
        self.session = session

    async def expire_overdue(self, user_id: int, now: datetime) -> None:
        """把已超过到期时间的生效中保单批量置为 expired"""
        await self.session.execute(
            update(Policy)
            .where(
                Policy.user_id == user_id,
                Policy.status == "active",
                Policy.expires_at.is_not(None),
                Policy.expires_at <= now,
            )
            .values(status="expired")
        )

    async def list_by_user(self, user_id: int, status: str | None) -> list[Policy]:
        conditions = [Policy.user_id == user_id]
        if status:
            conditions.append(Policy.status == status)
        result = await self.session.scalars(
            select(Policy)
            .where(*conditions)
            .order_by(
                Policy.effective_at.desc().nullslast(),
                Policy.created_at.desc(),
            )
        )
        return list(result.all())

    async def get_owned(self, user_id: int, policy_id: UUID) -> Policy | None:
        return await self.session.scalar(
            select(Policy).where(Policy.id == policy_id, Policy.user_id == user_id)
        )

    async def list_by_order_ids(self, order_ids: list[UUID]) -> list[Policy]:
        if not order_ids:
            return []
        result = await self.session.scalars(
            select(Policy)
            .where(Policy.order_id.in_(order_ids))
            .order_by(Policy.created_at.asc())
        )
        return list(result.all())

    async def list_by_order_id(self, order_id: UUID) -> list[Policy]:
        return await self.list_by_order_ids([order_id])
