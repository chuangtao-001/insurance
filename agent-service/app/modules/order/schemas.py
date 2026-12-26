from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.modules.policy.schemas import PolicyResponse

PAYMENT_METHODS = ("mock_wechat", "mock_alipay", "mock_balance")


class OrderItemInput(BaseModel):
    quote_id: UUID | None = None
    product_id: int | None = None
    plan_id: UUID | None = None
    item_id: UUID | None = None
    coverage_amount: Decimal | None = None
    premium: Decimal | None = None


class OrderCreateRequest(BaseModel):
    """创建投保订单请求

    支持两种来源：
    1. 方案项投保：plan_id + item_id（顾问保存方案后点击“去投保”）
    2. 单品直接投保：product_id
    """

    plan_id: UUID | None = None
    item_id: UUID | None = None
    product_id: int | None = None
    quote_ids: list[UUID] = Field(default_factory=list)
    quoteIds: list[UUID] | None = None
    idempotency_key: str | None = Field(default=None, max_length=160)
    thread_id: UUID | None = None
    threadId: str | None = None
    confirmation_id: str | None = None
    items: list[OrderItemInput] | None = None
    recommendation_snapshot: dict[str, Any] | None = None

    # 投保信息（保单信息步骤）
    holder_name: str | None = Field(default=None, max_length=80)
    insured_name: str | None = Field(default=None, max_length=80)
    insured_id_no: str | None = Field(default=None, max_length=40)
    insured_phone: str | None = Field(default=None, max_length=40)
    beneficiary: dict[str, Any] | None = None
    coverage_amount: Decimal | None = None
    annual_premium: Decimal | None = None
    payment_frequency: str = "annual"
    health_disclosure: dict[str, Any] | None = None

    @field_validator("idempotency_key", mode="before")
    @classmethod
    def normalize_idempotency_key(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip() or None
        return value

    @field_validator("holder_name", "insured_name", "insured_id_no", "insured_phone", mode="before")
    @classmethod
    def strip_text(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip() or None
        return value

    @model_validator(mode="after")
    def merge_camel_case_fields(self):
        if self.quoteIds and not self.quote_ids:
            self.quote_ids = self.quoteIds
        if self.thread_id is None and self.threadId:
            try:
                self.thread_id = UUID(self.threadId)
            except ValueError:
                pass
        if self.items and self.plan_id is None and self.item_id is None and self.product_id is None:
            first = self.items[0]
            self.plan_id = first.plan_id
            self.item_id = first.item_id
            self.product_id = first.product_id
        return self


class OrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: int
    thread_id: UUID | None = None
    order_number: str
    confirmation_id: str | None = None
    idempotency_key: str | None = None
    items: list[dict[str, Any]] = Field(default_factory=list)
    quote_ids: list[UUID] = Field(default_factory=list)
    total_premium: Decimal
    recommendation_snapshot: dict[str, Any] | None = None
    status: str
    plan_id: UUID | None = None
    item_id: UUID | None = None
    applicant: dict[str, Any] | None = None
    payment_method: str | None = None
    payment_txn_no: str | None = None
    paid_at: datetime | None = None
    policy_ids: list[UUID] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class OrderDetailResponse(OrderResponse):
    policies: list[PolicyResponse] = Field(default_factory=list)


class OrderListResponse(BaseModel):
    items: list[OrderResponse]


class PayOrderRequest(BaseModel):
    payment_method: str = "mock_wechat"


class PayOrderResponse(BaseModel):
    order: OrderDetailResponse
    policies: list[PolicyResponse] = Field(default_factory=list)
