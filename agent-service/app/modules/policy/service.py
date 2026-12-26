from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.common.schemas import ProductBrief
from app.modules.product.models import Product
from .exceptions import InvalidPolicyStatus, PolicyNotFound
from .helpers import is_expired, now_utc
from .models import Policy
from .repository import PolicyRepository
from .schemas import PolicyResponse

ALLOWED_STATUS_FILTERS = {"active", "expired", "terminated", "pending"}


async def build_policy_responses(
    session: AsyncSession,
    policies: list[Policy],
) -> list[PolicyResponse]:
    """批量组装保单响应：一次查询产品信息，避免 N+1"""

    if not policies:
        return []
    product_ids = {policy.product_id for policy in policies}
    products = {
        product.id: product
        for product in (
            await session.scalars(select(Product).where(Product.id.in_(product_ids)))
        ).all()
    }
    responses: list[PolicyResponse] = []
    for policy in policies:
        product = products.get(policy.product_id)
        responses.append(
            PolicyResponse(
                id=policy.id,
                user_id=policy.user_id,
                product_id=policy.product_id,
                policy_number=policy.policy_number,
                application_no=policy.application_no,
                status=policy.status,
                effective_at=policy.effective_at,
                expires_at=policy.expires_at,
                holder_name=policy.holder_name,
                insured_name=policy.insured_name,
                insured_id_no_masked=policy.insured_id_no_masked,
                insured_phone=policy.insured_phone,
                coverage_amount=policy.coverage_amount,
                premium_amount=policy.premium_amount,
                payment_frequency=policy.payment_frequency,
                beneficiary=policy.beneficiary,
                policy_snapshot=policy.policy_snapshot,
                coverage_snapshot=policy.coverage_snapshot,
                order_id=policy.order_id,
                plan_id=policy.plan_id,
                plan_item_id=policy.plan_item_id,
                paid_at=policy.paid_at,
                issued_at=policy.issued_at,
                created_at=policy.created_at,
                updated_at=policy.updated_at,
                product=ProductBrief.model_validate(product) if product else None,
            )
        )
    return responses


class PolicyService:

    def __init__(self, session: AsyncSession):
        self.session = session
        self.repository = PolicyRepository(session)

    async def list_policies(
        self,
        user_id: int,
        status: str | None = "active",
    ) -> list[PolicyResponse]:
        """查询当前用户的保单列表，默认只返回生效中保单，status=all 查全部"""

        normalized = (status or "active").strip().lower()
        if normalized != "all" and normalized not in ALLOWED_STATUS_FILTERS:
            raise InvalidPolicyStatus(f"不支持的保单状态筛选值：{status}")

        # 1.先把到期但状态仍为 active 的保单同步为 expired，再查询
        async with self.session.begin():
            await self.repository.expire_overdue(user_id, now_utc())
            policies = await self.repository.list_by_user(
                user_id,
                None if normalized == "all" else normalized,
            )

        # 2.组装响应（附带产品摘要）
        return await build_policy_responses(self.session, policies)

    async def get_policy(self, user_id: int, policy_id: UUID) -> PolicyResponse:
        """查询当前用户的保单详情，不存在或不属于当前用户均返回 404"""

        # 1.归属查询 + 过期同步
        async with self.session.begin():
            policy = await self.repository.get_owned(user_id, policy_id)
            if policy is None:
                raise PolicyNotFound()
            if is_expired(policy.status, policy.expires_at):
                policy.status = "expired"
                await self.session.flush()

        # 2.组装响应
        responses = await build_policy_responses(self.session, [policy])
        return responses[0]
