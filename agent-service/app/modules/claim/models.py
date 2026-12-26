from datetime import datetime
from decimal import Decimal
from uuid import UUID

from sqlalchemy import BigInteger, DateTime, Numeric, String, Text
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, UpdateAtMixin

# 保单模型已迁移到 policy 模块统一维护，这里重新导出以兼容理赔模块的历史引用
from app.modules.policy.models import Policy  # noqa: F401


class Claim(Base, UpdateAtMixin):
    """理赔记录

    注意：claims 表没有 created_at 列（用 submitted_at 表示提交时间），
    因此不继承 CreateAtMixin，只继承 UpdateAtMixin。
    """

    __tablename__ = "claims"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger)
    product_id: Mapped[int | None] = mapped_column(BigInteger)
    policy_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True))
    claim_number: Mapped[str | None] = mapped_column(String(60))
    claim_type: Mapped[str] = mapped_column(String(50))
    amount: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(30), default="submitted")
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
