from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from .helpers import (
    build_coverage_snapshot,
    compute_expires_at,
    make_application_no,
    make_policy_number,
    now_utc,
)
from .models import Policy


async def issue_policy(
    session: AsyncSession,
    *,
    user_id: int,
    product_id: int,
    holder_name: str | None,
    insured_name: str | None,
    insured_id_no_masked: str | None,
    insured_phone: str | None,
    coverage_amount: Decimal | None,
    premium_amount: Decimal | None,
    payment_frequency: str | None = "annual",
    beneficiary: dict | None = None,
    policy_snapshot: dict[str, Any] | None = None,
    coverage_snapshot: dict[str, Any] | None = None,
    product_category: str | None = None,
    order_id: UUID | None = None,
    plan_id: UUID | None = None,
    plan_item_id: UUID | None = None,
    effective_at: datetime | None = None,
) -> Policy:
    """签发一张生效中的教学保单并 flush 到当前事务。

    设计为不自行开启事务：由调用方（订单支付 / 方案项标记投保）控制事务边界，
    保证「支付成功 → 生成保单 → 方案项置为已投保」在同一事务内原子完成。
    """

    now = effective_at or now_utc()
    policy = Policy(
        id=uuid4(),
        user_id=user_id,
        product_id=product_id,
        policy_number=make_policy_number(now),
        application_no=make_application_no(now),
        status="active",
        effective_at=now,
        expires_at=compute_expires_at(now),
        holder_name=holder_name,
        insured_name=insured_name,
        insured_id_no_masked=insured_id_no_masked,
        insured_phone=insured_phone,
        coverage_amount=coverage_amount,
        premium_amount=premium_amount,
        payment_frequency=payment_frequency or "annual",
        beneficiary=beneficiary or {"type": "法定受益人"},
        policy_snapshot=policy_snapshot or {},
        coverage_snapshot=coverage_snapshot
        or build_coverage_snapshot(product_category, coverage_amount),
        paid_at=now,
        issued_at=now,
        order_id=order_id,
        plan_id=plan_id,
        plan_item_id=plan_item_id,
    )
    session.add(policy)
    await session.flush()
    return policy
