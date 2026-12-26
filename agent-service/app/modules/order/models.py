from datetime import datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import BigInteger, DateTime, Numeric, String
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.common.models import Base, CreateAtMixin, UpdateAtMixin


class Order(Base, CreateAtMixin, UpdateAtMixin):
    """投保订单（orders 表）：承载投保申请、支付结果与出单关联"""

    __tablename__ = "orders"

    id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    user_id: Mapped[int] = mapped_column(BigInteger)
    thread_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True))
    order_number: Mapped[str] = mapped_column(String(40), unique=True)
    confirmation_id: Mapped[str | None] = mapped_column(String(60))
    idempotency_key: Mapped[str | None] = mapped_column(String(160), unique=True)
    idempotency_fingerprint: Mapped[str | None] = mapped_column(String(64))
    items: Mapped[list] = mapped_column(JSONB, default=list)
    quote_ids: Mapped[list[UUID]] = mapped_column(
        ARRAY(PG_UUID(as_uuid=True)), default=list
    )
    total_premium: Mapped[Decimal] = mapped_column(Numeric(14, 2))
    recommendation_snapshot: Mapped[dict | None] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(30), default="pending_payment")
    plan_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True))
    item_id: Mapped[UUID | None] = mapped_column(PG_UUID(as_uuid=True))
    applicant: Mapped[dict | None] = mapped_column(JSONB)
    payment_method: Mapped[str | None] = mapped_column(String(30))
    payment_txn_no: Mapped[str | None] = mapped_column(String(80))
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    policy_ids: Mapped[list[UUID]] = mapped_column(
        ARRAY(PG_UUID(as_uuid=True)), default=list
    )
