from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.common.schemas import ProductBrief


def _empty_to_none(value: Any) -> Any:
    if isinstance(value, str) and not value.strip():
        return None
    return value


class PlanItemInput(BaseModel):
    """保存方案时的方案项输入"""

    product_id: int
    category: str | None = None
    priority: int = Field(default=1, ge=1)
    recommendation_reason: str | None = None
    annual_premium_budget: Decimal | None = None

    @field_validator("annual_premium_budget", mode="before")
    @classmethod
    def normalize_budget(cls, value: Any) -> Any:
        return _empty_to_none(value)

    @field_validator("recommendation_reason", mode="before")
    @classmethod
    def strip_reason(cls, value: Any) -> Any:
        if isinstance(value, str):
            return value.strip() or None
        return value


class InsurancePlanUpsertRequest(BaseModel):
    """创建或更新当前保险方案请求"""

    plan_name: str = Field(min_length=1, max_length=120)
    summary: str | None = None
    budget_note: str | None = None
    insured_profile: dict[str, Any] | None = None
    annual_premium_budget: Decimal | None = None
    items: list[PlanItemInput] = Field(min_length=1)

    @field_validator("plan_name", mode="before")
    @classmethod
    def strip_plan_name(cls, value: Any) -> Any:
        return value.strip() if isinstance(value, str) else value

    @field_validator("summary", "budget_note", mode="before")
    @classmethod
    def normalize_text(cls, value: Any) -> Any:
        return _empty_to_none(value)

    @field_validator("annual_premium_budget", mode="before")
    @classmethod
    def normalize_budget(cls, value: Any) -> Any:
        return _empty_to_none(value)


class PlanItemResponse(BaseModel):
    """方案项响应：在数据库字段基础上补充险种与产品摘要"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    plan_id: UUID
    product_id: int
    category: str
    priority: int
    recommendation_reason: str | None = None
    annual_premium_budget: Decimal | None = None
    status: str
    product: ProductBrief


class InsurancePlanResponse(BaseModel):
    """保险方案响应"""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: int
    plan_name: str
    summary: str | None = None
    budget_note: str | None = None
    insured_profile: dict[str, Any] | None = None
    status: str
    annual_premium_budget: Decimal | None = None
    version: int
    created_at: datetime
    updated_at: datetime
    items: list[PlanItemResponse] = Field(default_factory=list)


class InsurancePlanListResponse(BaseModel):
    items: list[InsurancePlanResponse]
