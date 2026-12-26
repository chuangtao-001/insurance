"""投保 / 支付 / 保单纯逻辑单元测试

覆盖：
- 证件号脱敏、保障期间计算、保障快照生成
- 方案整体状态推导
- 订单金额处理、幂等指纹
- 方案字段归一化与产品匹配（Agent 保存方案工具使用）
"""

from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace

from app.agents.plan_utils import normalize_plan_payload, resolve_product, safe_decimal
from app.modules.insurance_plan.status import compute_plan_status
from app.modules.order.helpers import (
    compute_order_fingerprint,
    money_str,
    parse_uuid,
    to_money,
)
from app.modules.policy.helpers import (
    build_coverage_snapshot,
    compute_expires_at,
    default_coverage_for,
    is_expired,
    make_application_no,
    make_order_number,
    make_payment_txn_no,
    make_policy_number,
    mask_id_no,
)


class TestPolicyHelpers:

    def test_mask_id_no(self):
        assert mask_id_no("110101199001011234") == "1101**********1234"
        assert mask_id_no("11010119900101123X") == "1101**********123X"
        assert mask_id_no(None) is None
        assert mask_id_no("   ") is None
        assert mask_id_no("123456") == "1****6"

    def test_compute_expires_at_normal(self):
        start = datetime(2026, 12, 26, 8, 0, tzinfo=timezone.utc)
        assert compute_expires_at(start) == datetime(2027, 12, 26, 8, 0, tzinfo=timezone.utc)

    def test_compute_expires_at_leap_day(self):
        # 闰年 2 月 29 日 + 1 年应落到次年 2 月 28 日，而不是抛异常
        start = datetime(2028, 2, 29, 0, 0, tzinfo=timezone.utc)
        assert compute_expires_at(start) == datetime(2029, 2, 28, 0, 0, tzinfo=timezone.utc)

    def test_build_coverage_snapshot_by_category(self):
        medical = build_coverage_snapshot("medical", Decimal("1000000"))
        assert medical["annual_limit"] == 1000000.0
        assert medical["deductible"] == 10000

        critical = build_coverage_snapshot("critical_illness", Decimal("500000"))
        assert critical["critical_illness_limit"] == 500000.0
        assert critical["medium_illness_limit"] == 300000.0
        assert critical["minor_illness_limit"] == 150000.0

        accident = build_coverage_snapshot("accident", Decimal("500000"))
        assert accident["accidental_death_limit"] == 500000.0
        assert accident["accidental_medical_limit"] == 50000.0

        life = build_coverage_snapshot("life", Decimal("800000"))
        assert life["death_benefit"] == 800000.0

    def test_default_coverage_and_unknown_category(self):
        assert default_coverage_for("medical") == Decimal("1000000.00")
        assert default_coverage_for("accident") == Decimal("500000.00")
        assert default_coverage_for(None) == Decimal("500000.00")
        snapshot = build_coverage_snapshot("unknown", None)
        assert snapshot["category"] == "unknown"

    def test_number_generators(self):
        now = datetime(2026, 12, 26, 10, 30, 0, tzinfo=timezone.utc)
        policy_numbers = {make_policy_number(now) for _ in range(10)}
        assert len(policy_numbers) == 10
        assert all(number.startswith("POL-20261226-") and len(number) <= 60 for number in policy_numbers)
        assert make_application_no(now).startswith("APP-20261226-")
        order_number = make_order_number(now)
        assert order_number.startswith("ORD-20261226103000-")
        assert len(order_number) <= 40
        assert make_payment_txn_no(now).startswith("PAY20261226103000")

    def test_is_expired_only_for_active_policy(self):
        now = datetime(2026, 12, 26, tzinfo=timezone.utc)
        past = datetime(2026, 1, 1, tzinfo=timezone.utc)
        future = datetime(2027, 1, 1, tzinfo=timezone.utc)
        assert is_expired("active", past, now) is True
        assert is_expired("active", future, now) is False
        assert is_expired("expired", past, now) is False
        assert is_expired("active", None, now) is False


class TestPlanStatus:

    def test_compute_plan_status(self):
        assert compute_plan_status([]) == "uninsured"
        assert compute_plan_status(["uninsured", "uninsured"]) == "uninsured"
        assert compute_plan_status(["insured", "uninsured"]) == "applying"
        assert compute_plan_status(["insured", "insured"]) == "insured"


class TestOrderHelpers:

    def test_money_conversion(self):
        assert to_money(600) == Decimal("600.00")
        assert to_money("1234.5") == Decimal("1234.50")
        assert to_money(None) == Decimal("0.00")
        assert to_money("not-a-number") == Decimal("0.00")
        assert money_str(Decimal("99.9")) == "99.90"

    def test_order_fingerprint_is_order_independent_and_content_sensitive(self):
        first = compute_order_fingerprint({"plan_id": "p1", "coverage_amount": 100})
        second = compute_order_fingerprint({"coverage_amount": 100, "plan_id": "p1"})
        changed = compute_order_fingerprint({"plan_id": "p1", "coverage_amount": 200})
        assert first == second
        assert first != changed
        assert len(first) == 64

    def test_parse_uuid(self):
        uuid_value = "11111111-1111-1111-1111-111111111111"
        assert str(parse_uuid(uuid_value)) == uuid_value
        assert parse_uuid(None) is None
        assert parse_uuid("not-a-uuid") is None


class TestPlanUtils:

    def test_safe_decimal_parses_model_text(self):
        assert safe_decimal("¥600/年") == Decimal("600.00")
        assert safe_decimal("每年 1200 元") == Decimal("1200.00")
        assert safe_decimal("5,000") == Decimal("5000.00")
        assert safe_decimal(None) is None
        assert safe_decimal("面议") is None
        assert safe_decimal(True) is None

    def test_normalize_plan_payload(self):
        normalized = normalize_plan_payload(
            {
                "name": "基础保障方案",
                "description": "医疗+意外",
                "budget_note": "年缴预算参考",
                "budget": "每年 1200 元",
                "profile": {"name": "张三", "age": 30},
                "products": [
                    {"product_name": "众安尊享e生", "reason": "医疗兜底"},
                    "invalid-item",
                ],
            }
        )
        assert normalized["plan_name"] == "基础保障方案"
        assert normalized["summary"] == "医疗+意外"
        assert normalized["budget_note"] == "年缴预算参考"
        assert normalized["annual_premium_budget"] == Decimal("1200.00")
        assert normalized["insured_profile"] == {"name": "张三", "age": 30}
        assert normalized["raw_items"] == [{"product_name": "众安尊享e生", "reason": "医疗兜底"}]

    def test_normalize_plan_payload_defaults(self):
        normalized = normalize_plan_payload({})
        assert normalized["plan_name"] == "我的保险方案"
        assert normalized["raw_items"] == []

    def test_resolve_product_by_id_name_and_fuzzy(self):
        products = [
            SimpleNamespace(id=6, name="众安尊享e生百万医疗险2026版"),
            SimpleNamespace(id=10, name="太平洋小蜜蜂6号综合意外险"),
        ]
        assert resolve_product({"product_id": 10}, products).id == 10
        assert resolve_product({"id": "6"}, products).id == 6
        assert resolve_product({"product_name": "太平洋小蜜蜂6号综合意外险"}, products).id == 10
        assert resolve_product({"name": "众安尊享e生"}, products).id == 6
        assert resolve_product({"product_name": "不存在的产品"}, products) is None
        assert resolve_product({}, products) is None
