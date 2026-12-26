from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from app.common.schemas import ProductBrief


class PolicyResponse(BaseModel):
    """保单响应（列表项与详情同构）"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: int
    product_id: int
    policy_number: str
    application_no: str | None = None
    status: str
    effective_at: datetime
    expires_at: datetime | None = None
    holder_name: str | None = None
    insured_name: str | None = None
    insured_id_no_masked: str | None = None
    insured_phone: str | None = None
    coverage_amount: Decimal | None = None
    premium_amount: Decimal | None = None
    payment_frequency: str | None = None
    beneficiary: dict | None = None
    policy_snapshot: dict | None = None
    coverage_snapshot: dict | None = None
    order_id: UUID | None = None
    plan_id: UUID | None = None
    plan_item_id: UUID | None = None
    paid_at: datetime | None = None
    issued_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    product: ProductBrief | None = None


class PolicyListResponse(BaseModel):
    items: list[PolicyResponse]
