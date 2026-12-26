from decimal import Decimal
from typing import TypeVar, Generic

from pydantic import BaseModel, ConfigDict, Field, field_validator


class BaseSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ProductBrief(BaseModel):
    """产品摘要，用于方案项/保单/订单中嵌套返回"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    clause_name: str | None = None
    category: str
    insurer: str | None = None
    image_url: str | None = None
    description: str | None = None
    min_premium: Decimal | None = None
    max_premium: Decimal | None = None
    target_group: str | None = None
    highlights: list[str] = Field(default_factory=list)
    status: str | None = None

    @field_validator("highlights", mode="before")
    @classmethod
    def normalize_highlights(cls, value: list[str] | None) -> list[str]:
        return value or []


# 定义一个通用 泛型
T = TypeVar("T")

class PageResult(BaseModel, Generic[T]):
    """通用分页结果"""

    items: list[T]
    page: int
    page_size: int
    total: int