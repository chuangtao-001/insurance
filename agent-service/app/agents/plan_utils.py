import re
from decimal import Decimal, InvalidOperation
from typing import Any


def safe_decimal(value: Any) -> Decimal | None:
    """把模型可能输出的 '5000元' / '5,000' 等文本尽量解析为金额，失败返回 None"""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float, Decimal)):
        try:
            return Decimal(str(value)).quantize(Decimal("0.01"))
        except InvalidOperation:
            return None
    if isinstance(value, str):
        cleaned = (
            value.replace(",", "")
            .replace("￥", "")
            .replace("¥", "")
            .replace("元", "")
            .replace("/年", "")
            .strip()
        )
        if not cleaned:
            return None
        try:
            return Decimal(cleaned).quantize(Decimal("0.01"))
        except InvalidOperation:
            # 处理「每年 1200 元」「预算约 5000」等带前后缀的文本
            match = re.search(r"\d+(?:\.\d+)?", cleaned)
            if match:
                try:
                    return Decimal(match.group(0)).quantize(Decimal("0.01"))
                except InvalidOperation:
                    return None
            return None
    return None


def resolve_product(raw_item: dict, products: list) -> Any | None:
    """根据模型给出的 product_id 或产品名称定位真实产品"""
    product_id = raw_item.get("product_id")
    if product_id is None:
        # 有些模型会把商品 ID 放在 id 字段里
        candidate = raw_item.get("id")
        if isinstance(candidate, (int, str)) and str(candidate).isdigit():
            product_id = int(candidate)
    if product_id is not None:
        try:
            target_id = int(product_id)
        except (TypeError, ValueError):
            target_id = None
        if target_id is not None:
            for product in products:
                if product.id == target_id:
                    return product

    name = (
        raw_item.get("product_name")
        or raw_item.get("name")
        or raw_item.get("title")
        or ""
    )
    if isinstance(name, str) and name.strip():
        target = name.strip()
        exact = [p for p in products if p.name == target]
        if exact:
            return exact[0]
        fuzzy = [p for p in products if target in p.name or p.name in target]
        if fuzzy:
            return fuzzy[0]
    return None


def normalize_plan_payload(plan: dict) -> dict:
    """把模型输出的方案字段归一化为统一的请求字段（纯函数，便于测试）"""

    def pick(*keys: str) -> Any:
        for key in keys:
            value = plan.get(key)
            if value not in (None, "", []):
                return value
        return None

    raw_items = pick("items", "plan_items", "products")
    if not isinstance(raw_items, list):
        raw_items = []
    return {
        "plan_name": str(pick("plan_name", "name", "title") or "我的保险方案")[:120],
        "summary": pick("summary", "description"),
        "budget_note": pick("budget_note", "budget_reason"),
        "insured_profile": pick("insured_profile", "profile") or {},
        "annual_premium_budget": safe_decimal(
            pick("annual_premium_budget", "budget")
        ),
        "raw_items": [item for item in raw_items if isinstance(item, dict)],
    }
