from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.modules.auth.models import User
from app.modules.insurance_plan.exceptions import (
    InsurancePlanNotFound,
    PlanItemAlreadyInsured,
    PlanItemNotFound,
)
from app.modules.insurance_plan.models import InsurancePlan, InsurancePlanItem
from app.modules.insurance_plan.status import compute_plan_status
from app.modules.policy.helpers import (
    build_coverage_snapshot,
    default_coverage_for,
    make_order_number,
    make_payment_txn_no,
    mask_id_no,
    now_utc,
)
from app.modules.policy.issuance import issue_policy
from app.modules.policy.models import Policy
from app.modules.policy.service import build_policy_responses
from app.modules.product.models import Product
from .helpers import compute_order_fingerprint, money_str, parse_uuid, to_money
from .exceptions import (
    IdempotencyConflict,
    InvalidOrderRequest,
    InvalidPaymentMethod,
    OrderNotPayable,
    OrderNotFound,
    ProductNotFound,
)
from .models import Order
from .repository import OrderRepository
from .schemas import (
    PAYMENT_METHODS,
    OrderCreateRequest,
    OrderDetailResponse,
    OrderResponse,
    PayOrderResponse,
)

logger = get_logger(__name__)


class OrderService:

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = OrderRepository(session)

    # ---------- 响应组装 ----------

    def _to_response(self, order: Order) -> OrderResponse:
        return OrderResponse(
            id=order.id,
            user_id=order.user_id,
            thread_id=order.thread_id,
            order_number=order.order_number,
            confirmation_id=order.confirmation_id,
            idempotency_key=order.idempotency_key,
            items=list(order.items or []),
            quote_ids=list(order.quote_ids or []),
            total_premium=order.total_premium,
            recommendation_snapshot=order.recommendation_snapshot,
            status=order.status,
            plan_id=order.plan_id,
            item_id=order.item_id,
            applicant=order.applicant,
            payment_method=order.payment_method,
            payment_txn_no=order.payment_txn_no,
            paid_at=order.paid_at,
            policy_ids=list(order.policy_ids or []),
            created_at=order.created_at,
            updated_at=order.updated_at,
        )

    async def _build_detail(self, user_id: int, order_id: UUID) -> OrderDetailResponse:
        order = await self.repository.get_owned(user_id, order_id)
        if order is None:
            raise OrderNotFound()
        policies = list(
            (
                await self.session.scalars(
                    select(Policy)
                    .where(Policy.order_id == order.id)
                    .order_by(Policy.created_at.asc())
                )
            ).all()
        )
        policy_responses = await build_policy_responses(self.session, policies)
        return OrderDetailResponse(
            **self._to_response(order).model_dump(),
            policies=policy_responses,
        )

    # ---------- 下单 ----------

    async def create_order(
        self,
        user_id: int,
        request: OrderCreateRequest,
    ) -> OrderResponse:
        """创建投保订单（待支付），支持幂等键。

        幂等保证：
        - 同一用户 + 同一幂等键 + 相同请求内容 → 返回原订单，不重复创建；
        - 同一幂等键但内容不同（或属于其他用户）→ 409 IDEMPOTENCY_CONFLICT；
        - 并发提交由数据库唯一索引兜底，捕获 IntegrityError 后回查原订单。
        """

        payload = request.model_dump(mode="json", exclude={"idempotency_key"})
        fingerprint = compute_order_fingerprint(payload)
        order_id: UUID | None = None

        try:
            async with self.session.begin():
                if request.idempotency_key:
                    existing = await self.repository.get_by_idempotency_key(
                        request.idempotency_key,
                        for_update=True,
                    )
                    if existing is not None:
                        if existing.user_id != user_id or (
                            existing.idempotency_fingerprint is not None
                            and existing.idempotency_fingerprint != fingerprint
                        ):
                            raise IdempotencyConflict()
                        order_id = existing.id

                if order_id is None:
                    order = await self._create_order_row(user_id, request, fingerprint)
                    order_id = order.id
        except IntegrityError:
            # 并发下同一幂等键同时插入：唯一索引冲突后回查已落库的订单
            if not request.idempotency_key:
                raise
            existing = await self.repository.get_by_idempotency_key(request.idempotency_key)
            if (
                existing is None
                or existing.user_id != user_id
                or (
                    existing.idempotency_fingerprint is not None
                    and existing.idempotency_fingerprint != fingerprint
                )
            ):
                raise IdempotencyConflict()
            order_id = existing.id

        order = await self.repository.get_owned(user_id, order_id)
        if order is None:
            raise OrderNotFound()
        logger.info(
            f"投保订单创建成功，user_id={user_id}, order_id={order.id}, order_number={order.order_number}"
        )
        return self._to_response(order)

    async def _create_order_row(
        self,
        user_id: int,
        request: OrderCreateRequest,
        fingerprint: str,
    ) -> Order:
        """在事务内解析投保来源并写入订单行"""

        # 1.解析方案/方案项/产品，并做归属校验
        plan: InsurancePlan | None = None
        item: InsurancePlanItem | None = None
        product: Product | None = None

        if request.plan_id is not None:
            plan = await self.session.get(InsurancePlan, request.plan_id)
            if plan is None or plan.user_id != user_id:
                raise InsurancePlanNotFound()

            if request.item_id is not None:
                item = await self.session.scalar(
                    select(InsurancePlanItem).where(
                        InsurancePlanItem.id == request.item_id,
                        InsurancePlanItem.plan_id == plan.id,
                    )
                )
                if item is None:
                    raise PlanItemNotFound()
            else:
                # 未指定方案项：自动选择方案中第一个未投保项
                item = await self.session.scalar(
                    select(InsurancePlanItem)
                    .where(
                        InsurancePlanItem.plan_id == plan.id,
                        InsurancePlanItem.status == "uninsured",
                    )
                    .order_by(
                        InsurancePlanItem.priority.asc(),
                        InsurancePlanItem.created_at.asc(),
                    )
                    .limit(1)
                )
                if item is None:
                    raise PlanItemAlreadyInsured("方案中没有待投保的方案项")

            if item.status == "insured":
                raise PlanItemAlreadyInsured()
            product = await self.session.get(Product, item.product_id)
        elif request.product_id is not None:
            product = await self.session.get(Product, request.product_id)
        else:
            raise InvalidOrderRequest("必须提供 plan_id + item_id 或 product_id")

        if product is None or product.status != "active":
            raise ProductNotFound()

        # 2.计算保额与保费（教学演示：优先用试算/方案预算，缺失时取产品最低保费）
        coverage_source = (
            request.coverage_amount
            if request.coverage_amount is not None
            else default_coverage_for(product.category)
        )
        coverage_amount = to_money(coverage_source)
        if item is not None and item.annual_premium_budget is not None:
            premium_source = item.annual_premium_budget
        else:
            premium_source = product.min_premium
        if request.annual_premium is not None:
            premium_source = request.annual_premium
        premium = to_money(premium_source)
        if coverage_amount <= 0:
            raise InvalidOrderRequest("保额必须大于 0")
        if premium <= 0:
            raise InvalidOrderRequest("保费必须大于 0（当前产品缺少有效保费，请先进行保费试算）")

        # 3.整理投保人/被保人信息：证件号只落库脱敏值
        user = await self.session.get(User, user_id)
        display_name = (user.display_name or user.username) if user else "演示用户"
        profile = (
            plan.insured_profile
            if plan is not None and isinstance(plan.insured_profile, dict)
            else {}
        )
        holder_name = (
            request.holder_name
            or profile.get("holder_name")
            or profile.get("name")
            or display_name
        )
        insured_name = (
            request.insured_name
            or profile.get("insured_name")
            or profile.get("name")
            or holder_name
        )
        beneficiary = request.beneficiary or {"type": "法定受益人"}
        applicant = {
            "holder_name": holder_name,
            "insured_name": insured_name,
            "insured_id_no_masked": mask_id_no(request.insured_id_no),
            "insured_phone": request.insured_phone,
            "beneficiary": beneficiary,
            "health_disclosure": request.health_disclosure or {},
        }

        # 4.推荐方案快照
        recommendation_snapshot: dict[str, Any] = {}
        if plan is not None:
            recommendation_snapshot.update(
                {
                    "plan_id": str(plan.id),
                    "plan_name": plan.plan_name,
                    "summary": plan.summary,
                    "budget_note": plan.budget_note,
                    "insured_profile": plan.insured_profile,
                    "annual_premium_budget": (
                        money_str(plan.annual_premium_budget)
                        if plan.annual_premium_budget is not None
                        else None
                    ),
                }
            )
        if isinstance(request.recommendation_snapshot, dict):
            recommendation_snapshot.update(request.recommendation_snapshot)

        order_items = [
            {
                "product_id": product.id,
                "product_name": product.name,
                "category": product.category,
                "plan_id": str(plan.id) if plan is not None else None,
                "item_id": str(item.id) if item is not None else None,
                "coverage_amount": money_str(coverage_amount),
                "premium": money_str(premium),
                "payment_frequency": request.payment_frequency or "annual",
                "recommendation_reason": item.recommendation_reason if item is not None else None,
            }
        ]

        order = Order(
            id=uuid4(),
            user_id=user_id,
            thread_id=request.thread_id,
            order_number=make_order_number(),
            confirmation_id=request.confirmation_id,
            idempotency_key=request.idempotency_key or None,
            idempotency_fingerprint=fingerprint,
            items=order_items,
            quote_ids=list(dict.fromkeys(request.quote_ids or [])),
            total_premium=premium,
            recommendation_snapshot=recommendation_snapshot or None,
            status="pending_payment",
            plan_id=plan.id if plan is not None else None,
            item_id=item.id if item is not None else None,
            applicant=applicant,
            policy_ids=[],
        )
        self.session.add(order)
        await self.session.flush()
        return order

    # ---------- 查询 ----------

    async def list_orders(self, user_id: int) -> list[OrderResponse]:
        orders = await self.repository.list_by_user(user_id)
        return [self._to_response(order) for order in orders]

    async def get_order(self, user_id: int, order_id: UUID) -> OrderDetailResponse:
        return await self._build_detail(user_id, order_id)

    # ---------- 取消 ----------

    async def cancel_order(self, user_id: int, order_id: UUID) -> OrderDetailResponse:
        async with self.session.begin():
            order = await self.repository.get_owned(user_id, order_id, for_update=True)
            if order is None:
                raise OrderNotFound()
            if order.status in ("paid", "completed", "pending_policy"):
                raise OrderNotPayable("已支付或出单中的订单不能取消")
            if order.status != "cancelled":
                order.status = "cancelled"
                await self.session.flush()
        return await self._build_detail(user_id, order_id)

    # ---------- 支付并出单 ----------

    async def pay_order(
        self,
        user_id: int,
        order_id: UUID,
        payment_method: str | None = None,
    ) -> PayOrderResponse:
        """模拟支付并出单（幂等、行锁防并发重复出单）。

        同一事务内完成：
        1. 锁定订单行（SELECT ... FOR UPDATE），防止并发重复支付；
        2. 已支付/已出单的订单直接返回已有保单（幂等）；
        3. 记录支付方式、流水号、支付时间；
        4. 按订单商品逐项签发保单；
        5. 将方案项置为 insured，并重算方案状态；
        6. 订单状态置为 completed。
        """

        method = (payment_method or "mock_wechat").strip().lower()
        if method not in PAYMENT_METHODS:
            raise InvalidPaymentMethod(
                f"不支持的支付方式：{payment_method}，可选值：{', '.join(PAYMENT_METHODS)}"
            )

        async with self.session.begin():
            order = await self.repository.get_owned(user_id, order_id, for_update=True)
            if order is None:
                raise OrderNotFound()

            if order.status in ("paid", "completed"):
                # 幂等：重复支付直接返回已有结果，不再出单
                pass
            elif order.status == "cancelled":
                raise OrderNotPayable("订单已取消，无法支付")
            else:
                now = now_utc()
                order.payment_method = method
                order.payment_txn_no = order.payment_txn_no or make_payment_txn_no(now)
                order.paid_at = order.paid_at or now
                order.status = "pending_policy"
                await self.session.flush()

                policies = list(
                    (
                        await self.session.scalars(
                            select(Policy).where(Policy.order_id == order.id)
                        )
                    ).all()
                )
                if not policies:
                    policies = await self._issue_order_policies(order)

                order.policy_ids = [policy.id for policy in policies]
                await self._mark_plan_items_insured(policies)
                order.status = "completed"
                await self.session.flush()

        detail = await self._build_detail(user_id, order_id)
        logger.info(
            f"订单支付出单成功，user_id={user_id}, order_id={order_id}, policies={len(detail.policies)}"
        )
        return PayOrderResponse(order=detail, policies=detail.policies)

    async def _issue_order_policies(self, order: Order) -> list[Policy]:
        """按订单商品签发保单（不自行开启事务，由 pay_order 控制事务边界）"""

        applicant = order.applicant or {}
        recommendation = order.recommendation_snapshot or {}
        issued: list[Policy] = []

        for entry in order.items or []:
            if not isinstance(entry, dict):
                continue
            product_id = entry.get("product_id")
            if product_id is None:
                continue
            product = await self.session.get(Product, int(product_id))
            if product is None:
                continue

            coverage_amount = to_money(
                entry.get("coverage_amount")
                if entry.get("coverage_amount") is not None
                else default_coverage_for(product.category)
            )
            premium_source = (
                entry.get("premium")
                if entry.get("premium") is not None
                else order.total_premium
            )
            premium_amount = to_money(premium_source)
            plan_id = parse_uuid(entry.get("plan_id")) or order.plan_id
            plan_item_id = parse_uuid(entry.get("item_id")) or order.item_id

            policy_snapshot = {
                "plan_id": str(plan_id) if plan_id else None,
                "plan_name": recommendation.get("plan_name"),
                "item_id": str(plan_item_id) if plan_item_id else None,
                "product_id": product.id,
                "product_name": product.name,
                "category": product.category,
                "recommendation_reason": entry.get("recommendation_reason"),
                "order_number": order.order_number,
                "summary": recommendation.get("summary"),
                "health_disclosure": applicant.get("health_disclosure") or {},
            }
            policy = await issue_policy(
                self.session,
                user_id=order.user_id,
                product_id=product.id,
                holder_name=applicant.get("holder_name"),
                insured_name=applicant.get("insured_name"),
                insured_id_no_masked=applicant.get("insured_id_no_masked"),
                insured_phone=applicant.get("insured_phone"),
                coverage_amount=coverage_amount,
                premium_amount=premium_amount,
                payment_frequency=entry.get("payment_frequency") or "annual",
                beneficiary=applicant.get("beneficiary"),
                policy_snapshot=policy_snapshot,
                coverage_snapshot=build_coverage_snapshot(product.category, coverage_amount),
                product_category=product.category,
                order_id=order.id,
                plan_id=plan_id,
                plan_item_id=plan_item_id,
            )
            issued.append(policy)

        if not issued:
            raise InvalidOrderRequest("订单缺少可出单的商品信息，无法出单")
        return issued

    async def _mark_plan_items_insured(self, policies: list[Policy]) -> None:
        """投保成功后把对应方案项置为已投保，并重算方案整体状态"""

        item_ids = {policy.plan_item_id for policy in policies if policy.plan_item_id is not None}
        for item_id in item_ids:
            item = await self.session.get(InsurancePlanItem, item_id)
            if item is None:
                continue
            if item.status != "insured":
                item.status = "insured"
                await self.session.flush()
            plan = await self.session.get(InsurancePlan, item.plan_id)
            if plan is not None:
                statuses = (
                    await self.session.scalars(
                        select(InsurancePlanItem.status).where(
                            InsurancePlanItem.plan_id == plan.id
                        )
                    )
                ).all()
                plan.status = compute_plan_status(statuses)
                await self.session.flush()
