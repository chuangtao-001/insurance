import hashlib
import json
from decimal import Decimal, InvalidOperation
from typing import Any
from uuid import UUID


def to_money(value: Any) -> Decimal:
    """把金额统一转为两位小数的 Decimal"""
    if value is None or value == "":
        return Decimal("0.00")
    try:
        return Decimal(str(value)).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError):
        return Decimal("0.00")


def money_str(value: Any) -> str:
    return f"{to_money(value):.2f}"


def compute_order_fingerprint(payload: dict[str, Any]) -> str:
    """下单请求内容指纹：同一幂等键但内容不同 → 冲突，防止误复用幂等键"""
    canonical = json.dumps(payload, sort_keys=True, default=str, ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def parse_uuid(value: Any) -> UUID | None:
    if value is None or value == "":
        return None
    if isinstance(value, UUID):
        return value
    try:
        return UUID(str(value))
    except (ValueError, AttributeError, TypeError):
        return None
