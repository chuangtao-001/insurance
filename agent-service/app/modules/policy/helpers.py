"""保单相关的纯函数：证件脱敏、保障期间计算、保单号/投保单号生成、保障快照。

抽成纯函数便于单元测试，不依赖数据库与请求上下文。
"""

import secrets
from datetime import datetime, timezone
from decimal import Decimal

DEFAULT_COVERAGE_BY_CATEGORY: dict[str, Decimal] = {
    "medical": Decimal("1000000.00"),
    "critical_illness": Decimal("500000.00"),
    "accident": Decimal("500000.00"),
    "life": Decimal("500000.00"),
}

# 教学演示保单默认保障期（年）
DEFAULT_POLICY_YEARS = 1


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def mask_id_no(value: str | None) -> str | None:
    """证件号脱敏：保留前 4 位和后 4 位，中间用 * 代替。

    后端只持久化脱敏后的证件号，避免把明文身份证写入数据库。
    """
    if not value:
        return None
    cleaned = value.strip().upper()
    if not cleaned:
        return None
    if len(cleaned) <= 2:
        return "*" * len(cleaned)
    if len(cleaned) <= 8:
        return cleaned[0] + "*" * (len(cleaned) - 2) + cleaned[-1]
    return f"{cleaned[:4]}{'*' * (len(cleaned) - 8)}{cleaned[-4:]}"


def _add_years(value: datetime, years: int) -> datetime:
    """在时间上增加自然年（处理 2 月 29 日）"""
    try:
        return value.replace(year=value.year + years)
    except ValueError:
        # 闰年 2 月 29 日 + 1 年 → 次年 2 月 28 日
        return value.replace(year=value.year + years, day=28)


def compute_expires_at(
    effective_at: datetime,
    years: int = DEFAULT_POLICY_YEARS,
) -> datetime:
    """按生效时间计算保单到期时间（默认 1 年）"""
    return _add_years(effective_at, years)


def default_coverage_for(category: str | None) -> Decimal:
    """不同险种的默认演示保额"""
    return DEFAULT_COVERAGE_BY_CATEGORY.get(category or "", Decimal("500000.00"))


def build_coverage_snapshot(
    category: str | None,
    coverage_amount: Decimal | float | str | None,
) -> dict:
    """生成理赔演示使用的保障责任摘要快照"""
    amount = Decimal(str(coverage_amount or 0))
    snapshot: dict = {
        "category": category or "unknown",
        "coverage_amount": float(amount),
    }
    if category == "medical":
        snapshot["annual_limit"] = float(amount)
        snapshot["deductible"] = 10000
    elif category == "critical_illness":
        snapshot["critical_illness_limit"] = float(amount)
        snapshot["medium_illness_limit"] = float((amount * Decimal("0.6")).quantize(Decimal("0.01")))
        snapshot["minor_illness_limit"] = float((amount * Decimal("0.3")).quantize(Decimal("0.01")))
    elif category == "accident":
        snapshot["accidental_death_limit"] = float(amount)
        snapshot["accidental_medical_limit"] = float(min(amount * Decimal("0.1"), Decimal("50000")))
    elif category == "life":
        snapshot["death_benefit"] = float(amount)
    return snapshot


def _stamp(now: datetime) -> str:
    return now.strftime("%Y%m%d%H%M%S")


def make_policy_number(now: datetime | None = None) -> str:
    current = now or now_utc()
    return f"POL-{current.strftime('%Y%m%d')}-{secrets.token_hex(4).upper()}"


def make_application_no(now: datetime | None = None) -> str:
    current = now or now_utc()
    return f"APP-{current.strftime('%Y%m%d')}-{secrets.token_hex(4).upper()}"


def make_order_number(now: datetime | None = None) -> str:
    current = now or now_utc()
    return f"ORD-{_stamp(current)}-{secrets.token_hex(4).upper()}"


def make_payment_txn_no(now: datetime | None = None) -> str:
    current = now or now_utc()
    return f"PAY{_stamp(current)}{secrets.token_hex(5).upper()}"


def is_expired(policy_status: str, expires_at: datetime | None, now: datetime | None = None) -> bool:
    """判断一张生效中的保单是否已过期"""
    if policy_status != "active" or expires_at is None:
        return False
    current = now or now_utc()
    return expires_at <= current


__all__ = [
    "DEFAULT_COVERAGE_BY_CATEGORY",
    "DEFAULT_POLICY_YEARS",
    "build_coverage_snapshot",
    "compute_expires_at",
    "default_coverage_for",
    "is_expired",
    "make_application_no",
    "make_order_number",
    "make_payment_txn_no",
    "make_policy_number",
    "mask_id_no",
    "now_utc",
]
