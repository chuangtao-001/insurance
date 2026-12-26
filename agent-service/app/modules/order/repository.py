from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .models import Order


class OrderRepository:

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_owned(
        self,
        user_id: int,
        order_id: UUID,
        *,
        for_update: bool = False,
    ) -> Order | None:
        statement = select(Order).where(
            Order.id == order_id,
            Order.user_id == user_id,
        )
        if for_update:
            statement = statement.with_for_update()
        return await self.session.scalar(statement)

    async def get_by_idempotency_key(
        self,
        idempotency_key: str,
        *,
        for_update: bool = False,
    ) -> Order | None:
        statement = select(Order).where(Order.idempotency_key == idempotency_key)
        if for_update:
            statement = statement.with_for_update()
        return await self.session.scalar(statement)

    async def list_by_user(self, user_id: int) -> list[Order]:
        result = await self.session.scalars(
            select(Order)
            .where(Order.user_id == user_id)
            .order_by(Order.created_at.desc(), Order.order_number.desc())
        )
        return list(result.all())
