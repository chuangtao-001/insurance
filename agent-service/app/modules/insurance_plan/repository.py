from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.product.models import Product
from .models import InsurancePlan, InsurancePlanItem


class InsurancePlanRepository:

    def __init__(self, session: AsyncSession):
        self.session = session

    async def list_by_user(self, user_id: int) -> list[InsurancePlan]:
        result = await self.session.scalars(
            select(InsurancePlan)
            .where(InsurancePlan.user_id == user_id)
            .order_by(InsurancePlan.updated_at.desc(), InsurancePlan.created_at.desc())
        )
        return list(result.all())

    async def get_owned(
        self,
        user_id: int,
        plan_id: UUID,
        *,
        for_update: bool = False,
    ) -> InsurancePlan | None:
        statement = select(InsurancePlan).where(
            InsurancePlan.id == plan_id,
            InsurancePlan.user_id == user_id,
        )
        if for_update:
            statement = statement.with_for_update()
        return await self.session.scalar(statement)

    async def get_by_id(self, plan_id: UUID) -> InsurancePlan | None:
        return await self.session.get(InsurancePlan, plan_id)

    async def latest_open_plan(
        self,
        user_id: int,
        *,
        for_update: bool = False,
    ) -> InsurancePlan | None:
        """最近更新且尚未全部投保的方案（用于“当前方案”）"""
        statement = (
            select(InsurancePlan)
            .where(
                InsurancePlan.user_id == user_id,
                InsurancePlan.status != "insured",
            )
            .order_by(InsurancePlan.updated_at.desc(), InsurancePlan.created_at.desc())
            .limit(1)
        )
        if for_update:
            statement = statement.with_for_update()
        return await self.session.scalar(statement)

    async def list_items(self, plan_ids: list[UUID]) -> list[InsurancePlanItem]:
        if not plan_ids:
            return []
        result = await self.session.scalars(
            select(InsurancePlanItem)
            .where(InsurancePlanItem.plan_id.in_(plan_ids))
            .order_by(
                InsurancePlanItem.priority.asc(),
                InsurancePlanItem.created_at.asc(),
            )
        )
        return list(result.all())

    async def get_item(self, plan_id: UUID, item_id: UUID) -> InsurancePlanItem | None:
        return await self.session.scalar(
            select(InsurancePlanItem).where(
                InsurancePlanItem.id == item_id,
                InsurancePlanItem.plan_id == plan_id,
            )
        )

    async def get_products(self, product_ids: list[int]) -> dict[int, Product]:
        if not product_ids:
            return {}
        result = await self.session.scalars(
            select(Product).where(Product.id.in_(set(product_ids)))
        )
        return {product.id: product for product in result.all()}
