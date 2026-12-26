from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import ProductBrief
from app.core.logging import get_logger
from app.modules.auth.models import User
from app.modules.policy.issuance import issue_policy
from app.modules.policy.helpers import build_coverage_snapshot, default_coverage_for
from .exceptions import (
    InsurancePlanNotFound,
    InvalidPlanRequest,
    PlanItemNotFound,
)
from .models import InsurancePlan, InsurancePlanItem
from .repository import InsurancePlanRepository
from .schemas import (
    InsurancePlanResponse,
    InsurancePlanUpsertRequest,
    PlanItemResponse,
)
from .status import compute_plan_status

logger = get_logger(__name__)


class InsurancePlanService:

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = InsurancePlanRepository(session)

    async def _build_responses(
        self,
        plans: list[InsurancePlan],
    ) -> list[InsurancePlanResponse]:
        """批量组装方案响应：一次查询方案项、一次查询产品，避免 N+1"""

        if not plans:
            return []
        plan_ids = [plan.id for plan in plans]
        items = await self.repository.list_items(plan_ids)
        products = await self.repository.get_products([item.product_id for item in items])
        items_by_plan: dict[UUID, list[InsurancePlanItem]] = {plan_id: [] for plan_id in plan_ids}
        for item in items:
            items_by_plan.setdefault(item.plan_id, []).append(item)

        responses: list[InsurancePlanResponse] = []
        for plan in plans:
            plan_items: list[PlanItemResponse] = []
            for item in items_by_plan.get(plan.id, []):
                product = products.get(item.product_id)
                if product is None:
                    # 外键保证产品存在；极端脏数据跳过，避免整个列表失败
                    logger.warning(f"方案项引用的产品不存在，item_id={item.id}, product_id={item.product_id}")
                    continue
                plan_items.append(
                    PlanItemResponse(
                        id=item.id,
                        plan_id=item.plan_id,
                        product_id=item.product_id,
                        category=product.category,
                        priority=item.priority,
                        recommendation_reason=item.recommendation_reason,
                        annual_premium_budget=item.annual_premium_budget,
                        status=item.status,
                        product=ProductBrief.model_validate(product),
                    )
                )
            responses.append(
                InsurancePlanResponse(
                    id=plan.id,
                    user_id=plan.user_id,
                    plan_name=plan.plan_name,
                    summary=plan.summary,
                    budget_note=plan.budget_note,
                    insured_profile=plan.insured_profile,
                    status=plan.status,
                    annual_premium_budget=plan.annual_premium_budget,
                    version=plan.version,
                    created_at=plan.created_at,
                    updated_at=plan.updated_at,
                    items=plan_items,
                )
            )
        return responses

    async def list_plans(self, user_id: int) -> list[InsurancePlanResponse]:
        """查询当前用户的全部保险方案"""

        plans = await self.repository.list_by_user(user_id)
        return await self._build_responses(plans)

    async def get_plan(self, user_id: int, plan_id: UUID) -> InsurancePlanResponse:
        """按 ID 查询当前用户的保险方案（归属校验）"""

        plan = await self.repository.get_owned(user_id, plan_id)
        if plan is None:
            raise InsurancePlanNotFound()
        responses = await self._build_responses([plan])
        return responses[0]

    async def get_current(self, user_id: int) -> InsurancePlanResponse:
        """查询当前用户最近使用且尚未全部投保的方案"""

        plan = await self.repository.latest_open_plan(user_id)
        if plan is None:
            raise InsurancePlanNotFound()
        responses = await self._build_responses([plan])
        return responses[0]

    async def upsert_current(
        self,
        user_id: int,
        request: InsurancePlanUpsertRequest,
    ) -> InsurancePlanResponse:
        """创建或更新当前保险方案及方案项。

        - 存在未全部投保的方案 → 在原方案上更新，version + 1
        - 不存在（首次或旧方案已全部投保）→ 新建方案，version = 1
        - 同一 product_id 的方案项复用原记录并保留其投保状态，避免重复投保/重复出单
        """

        # 1.校验方案项产品（重复、存在、上架）
        product_ids = [item.product_id for item in request.items]
        if len(set(product_ids)) != len(product_ids):
            raise InvalidPlanRequest("方案项中的产品不能重复")

        async with self.session.begin():
            products = await self.repository.get_products(product_ids)
            invalid_ids = [
                product_id
                for product_id in product_ids
                if product_id not in products or products[product_id].status != "active"
            ]
            if invalid_ids:
                raise InvalidPlanRequest(f"方案项引用的产品不存在或已下架：{invalid_ids}")

            # 2.定位当前方案（加行锁，避免并发保存产生两份“当前方案”）
            plan = await self.repository.latest_open_plan(user_id, for_update=True)
            existing_items: dict[int, InsurancePlanItem] = {}
            if plan is None:
                plan = InsurancePlan(
                    id=uuid4(),
                    user_id=user_id,
                    plan_name=request.plan_name,
                    summary=request.summary,
                    budget_note=request.budget_note,
                    insured_profile=request.insured_profile or {},
                    annual_premium_budget=request.annual_premium_budget,
                    status="uninsured",
                    version=1,
                )
                self.session.add(plan)
                await self.session.flush()
            else:
                plan.plan_name = request.plan_name
                plan.summary = request.summary
                plan.budget_note = request.budget_note
                if request.insured_profile is not None:
                    plan.insured_profile = request.insured_profile
                plan.version = (plan.version or 1) + 1
                existing_items = {
                    item.product_id: item
                    for item in await self.repository.list_items([plan.id])
                }

            # 3.同步方案项：新增、更新、删除
            requested_product_ids = set(product_ids)
            status_by_product: dict[int, str] = {}
            for item_input in request.items:
                existing = existing_items.get(item_input.product_id)
                if existing is not None:
                    existing.priority = item_input.priority
                    existing.recommendation_reason = item_input.recommendation_reason
                    existing.annual_premium_budget = item_input.annual_premium_budget
                    # 保留已投保方案项的 insured 状态，防止重新保存后重复投保
                    status_by_product[item_input.product_id] = existing.status
                else:
                    new_item = InsurancePlanItem(
                        id=uuid4(),
                        plan_id=plan.id,
                        product_id=item_input.product_id,
                        priority=item_input.priority,
                        recommendation_reason=item_input.recommendation_reason,
                        annual_premium_budget=item_input.annual_premium_budget,
                        status="uninsured",
                    )
                    self.session.add(new_item)
                    existing_items[item_input.product_id] = new_item
                    status_by_product[item_input.product_id] = "uninsured"

            for product_id, existing in existing_items.items():
                if product_id not in requested_product_ids:
                    await self.session.delete(existing)

            # 4.重算方案整体状态与预算
            plan.status = compute_plan_status(status_by_product.values())
            if request.annual_premium_budget is not None:
                plan.annual_premium_budget = request.annual_premium_budget
            else:
                budgets = [
                    item.annual_premium_budget
                    for item in request.items
                    if item.annual_premium_budget is not None
                ]
                plan.annual_premium_budget = (
                    sum(budgets, Decimal("0.00")) if budgets else None
                )

            await self.session.flush()
            plan_id = plan.id

        logger.info(
            f"保险方案保存成功，user_id={user_id}, plan_id={plan_id}, items={len(request.items)}"
        )
        return await self.get_plan(user_id, plan_id)

    async def mark_item_insured(
        self,
        user_id: int,
        plan_id: UUID,
        item_id: UUID,
    ) -> InsurancePlanResponse:
        """演示接口：把方案项标记为已投保，并同步生成教学保单（幂等）。

        正式的投保/支付闭环走订单接口；该接口保留用于兼容旧版接口文档与前端旧入口。
        """

        async with self.session.begin():
            # 1.校验方案归属与方案项归属
            plan = await self.repository.get_owned(user_id, plan_id, for_update=True)
            if plan is None:
                raise InsurancePlanNotFound()
            item = await self.repository.get_item(plan_id, item_id)
            if item is None:
                raise PlanItemNotFound()

            # 2.已投保则幂等返回，不重复出单
            if item.status != "insured":
                product = await self.repository.get_products([item.product_id])
                product_obj = product.get(item.product_id)
                if product_obj is None:
                    raise InvalidPlanRequest(f"方案项引用的产品不存在：{item.product_id}")

                profile = plan.insured_profile or {}
                user = await self.session.get(User, user_id)
                fallback_name = (
                    (user.display_name or user.username) if user else "演示用户"
                )
                insured_name = (
                    profile.get("name")
                    or profile.get("insured_name")
                    or fallback_name
                )
                coverage_amount = default_coverage_for(product_obj.category)
                premium_amount = (
                    item.annual_premium_budget
                    if item.annual_premium_budget is not None
                    else product_obj.min_premium
                )
                await issue_policy(
                    self.session,
                    user_id=user_id,
                    product_id=product_obj.id,
                    holder_name=insured_name,
                    insured_name=insured_name,
                    insured_id_no_masked=None,
                    insured_phone=profile.get("phone"),
                    coverage_amount=coverage_amount,
                    premium_amount=premium_amount,
                    payment_frequency="annual",
                    beneficiary={"type": "法定受益人"},
                    policy_snapshot={
                        "plan_id": str(plan.id),
                        "plan_name": plan.plan_name,
                        "item_id": str(item.id),
                        "product_id": product_obj.id,
                        "product_name": product_obj.name,
                        "category": product_obj.category,
                        "recommendation_reason": item.recommendation_reason,
                    },
                    coverage_snapshot=build_coverage_snapshot(
                        product_obj.category, coverage_amount
                    ),
                    product_category=product_obj.category,
                    plan_id=plan.id,
                    plan_item_id=item.id,
                )
                item.status = "insured"
                await self.session.flush()

                statuses = (
                    await self.session.scalars(
                        select(InsurancePlanItem.status).where(
                            InsurancePlanItem.plan_id == plan.id
                        )
                    )
                ).all()
                plan.status = compute_plan_status(statuses)
                await self.session.flush()

        logger.info(
            f"方案项标记已投保，user_id={user_id}, plan_id={plan_id}, item_id={item_id}"
        )
        return await self.get_plan(user_id, plan_id)
