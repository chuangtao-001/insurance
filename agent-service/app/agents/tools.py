from decimal import Decimal

from langchain.tools import tool
from langgraph.prebuilt import ToolRuntime
from langgraph.config import get_stream_writer
from fastapi.encoders import jsonable_encoder
from langgraph.types import interrupt
from sqlalchemy import select

from app.infra.database import AsyncSessionFactory
from app.modules.insurance_plan.schemas import InsurancePlanUpsertRequest, PlanItemInput
from app.modules.insurance_plan.service import InsurancePlanService
from app.modules.product.models import Product
from app.modules.product.service import ProductService
from app.rag.models import ParentChunk
from app.agents.decisions import decide_plan_save
from app.agents.plan_utils import normalize_plan_payload, resolve_product, safe_decimal
from app.agents.schemas import InsuranceAgentContext


@tool
async def query_candidate_products(
    categories: list[str],
    premium_min: Decimal | None = None,
    limit_per_category: int = 5
):
    """
    根据险种和保费条件查询可用于推荐的候选保险产品。当用户咨询具体保险产品或需要保险产品推荐时使用。

    Args:
        categories: 产品分类列表，可选值为 medical、critical_illness、life、accident。
        premium_min: 最低保费上限，可选参数，只返回最低保费小于该值的产品。
        limit_per_category: 每个险种最多返回的产品数量，可选参数，默认5。
    """

    async with AsyncSessionFactory() as session:
        # 1.初始化Service
        service = ProductService(session)
        # 2.调用Service，得到候选产品
        products: list[Product] = await service.list_candidates(
            categories,
            premium_min,
            limit_per_category
        )
        # 3.返回给AI，最好把Product处理成json返回，json就是字符串
        return jsonable_encoder(products)

@tool
async def retrieve_insurance_clause(
    query: str,
    k: int,
    product_id: int | None = None,
    product_name: str | None = None,
):
    """查询指定保险产品的条款内容。当不确定产品ID时，可以传产品名称（product_name），工具会自动查询准确的ID。

    Args:
        query: 需要从保险条款中查询的问题。
        k: 返回的文档的数量
        product_id: 保险产品ID，与 product_name 二选一，优先使用。
        product_name: 保险产品名称，用于在产品ID不确定时自动查询准确的ID。
    """

    # 1.如果没有传product_id，则根据product_name查询准确的产品ID
    if product_id is None:
        if not product_name:
            return {"error": "必须提供 product_id 或 product_name 之一"}

        async with AsyncSessionFactory() as session:
            service = ProductService(session)
            products = await service.list_product()
            # 按产品名称匹配（模糊匹配，取第一个包含关键词的）
            matched = [
                p for p in products
                if product_name in p.name or p.name in product_name
            ]
            if not matched:
                return {
                    "error": f"未找到名称为「{product_name}」的产品，请先调用 query_candidate_products 查询产品列表确认名称"
                }
            product_id = matched[0].id

    # 2.导入Retriever
    from app.rag import retriever

    # 3.检索
    chunks: list[ParentChunk] = await retriever.retrieve(query, k, product_id)

    # 4.把查询到的ParentChunk组装成带source_id的文本，供模型引用
    results = []
    clause_sources = []
    for index, chunk in enumerate(chunks, start=1):
        source_id = f"ref-{index:03d}"
        results.append(
            f"[{source_id}]\n section_path: {chunk.section_path}\n content:{chunk.content}"
        )
        clause_sources.append(
            {
                "source_id": source_id,
                "clause_name": chunk.clause_name,
                "section_path": chunk.section_path,
                "content": chunk.content,
            }
        )

    # 5.通过custom事件把引用来源实时发送给前端（用于条款溯源展示）
    #    注意：custom事件不会自动写入Graph State，引用信息的持久化由chat.service在流结束后处理
    stream_writer = get_stream_writer()
    stream_writer(
        {
            "type": "additional_info",
            "data": {"clause_sources": clause_sources},
        }
    )

    return results


async def _persist_plan(user_id: int, plan: dict) -> dict:
    """把用户确认后的方案落库，并整理出前端产品卡片所需的附加信息"""

    normalized = normalize_plan_payload(plan)
    if not normalized["raw_items"]:
        return {"saved": False, "message": "方案中没有可投保的产品项，未保存"}

    # 只允许保存上架产品（查询放在独立 session，避免提前开启事务）
    async with AsyncSessionFactory() as catalog_session:
        products = list(
            (
                await catalog_session.scalars(
                    select(Product).where(Product.status == "active").order_by(Product.id.asc())
                )
            ).all()
        )

    # 方案项输入
    item_inputs: list[PlanItemInput] = []
    seen_product_ids: set[int] = set()
    for index, raw_item in enumerate(normalized["raw_items"], start=1):
        product = resolve_product(raw_item, products)
        if product is None or product.id in seen_product_ids:
            continue
        seen_product_ids.add(product.id)
        budget = safe_decimal(
            raw_item.get("annual_premium_budget")
            or raw_item.get("premium_budget")
            or raw_item.get("premium")
            or raw_item.get("budget")
        )
        reason = (
            raw_item.get("recommendation_reason")
            or raw_item.get("reason")
            or raw_item.get("description")
        )
        priority_raw = raw_item.get("priority")
        try:
            priority = max(1, int(priority_raw)) if priority_raw is not None else index
        except (TypeError, ValueError):
            priority = index
        item_inputs.append(
            PlanItemInput(
                product_id=product.id,
                category=product.category,
                priority=priority,
                recommendation_reason=str(reason)[:500] if reason else None,
                annual_premium_budget=budget,
            )
        )

    if not item_inputs:
        return {
            "saved": False,
            "message": "方案中的产品未能在商城中匹配到上架产品，未保存，请确认产品名称或产品ID",
        }

    request = InsurancePlanUpsertRequest(
        plan_name=normalized["plan_name"],
        summary=normalized["summary"],
        budget_note=normalized["budget_note"],
        insured_profile=normalized["insured_profile"]
        if isinstance(normalized["insured_profile"], dict)
        else {},
        annual_premium_budget=normalized["annual_premium_budget"],
        items=item_inputs,
    )
    async with AsyncSessionFactory() as session:
        saved = await InsurancePlanService(session).upsert_current(user_id, request)

    products_payload = []
    for item in saved.items:
        product = item.product
        products_payload.append(
            {
                "id": str(item.id),
                "plan_id": str(saved.id),
                "plan_name": saved.plan_name,
                "product_id": item.product_id,
                "name": product.name,
                "category": product.category,
                "image_url": product.image_url,
                "description": product.description,
                "min_premium": str(product.min_premium) if product.min_premium is not None else None,
                "annual_premium_budget": (
                    str(item.annual_premium_budget)
                    if item.annual_premium_budget is not None
                    else (str(product.min_premium) if product.min_premium is not None else None)
                ),
                "target_group": product.target_group,
                "highlights": product.highlights,
                "recommendation_reason": item.recommendation_reason,
                "status": item.status,
            }
        )

    return {
        "saved": True,
        "plan_id": str(saved.id),
        "plan_name": saved.plan_name,
        "status": saved.status,
        "version": saved.version,
        "items": [
            {
                "item_id": str(item.id),
                "product_id": item.product_id,
                "product_name": item.product.name,
                "status": item.status,
                "annual_premium_budget": str(item.annual_premium_budget)
                if item.annual_premium_budget is not None
                else None,
            }
            for item in saved.items
        ],
        "products_payload": products_payload,
        "message": f"保险方案「{saved.plan_name}」保存成功，共 {len(saved.items)} 个产品，可在页面点击“去投保”完成投保支付",
    }


@tool
async def save_insurance_plan(
    plan: dict,
    runtime: ToolRuntime[InsuranceAgentContext],
) -> dict:
    """在用户确认后，保存当前保险推荐方案。

    该工具会先把方案交给用户确认（通过 interrupt 中断流程），
    用户确认后再落库到 insurance_plans / insurance_plan_items，并向前端推送产品卡片（带方案项 ID，可直接去投保）。

    Args:
        plan: 保险推荐方案，包含方案名称(plan_name)、摘要(summary)、预算说明(budget_note)、
              年缴预算(annual_premium_budget)、被保人画像(insured_profile)以及方案项列表(items)。
              items 每项包含 product_id 或产品名称(product_name)、投保理由(recommendation_reason)、
              年缴预算参考(annual_premium_budget)。
    """

    # 1.中断执行，把方案发给用户确认
    decision = interrupt(
        {
            "plan": plan,
            "confirm_info": "是否确认保存这份保险推荐方案？",
            "action": ["approve", "reject"],
        }
    )

    # 2.用户未确认：不写库，直接返回取消结果
    user_id = runtime.context.user_id
    if not decision or decision.get("action") != "approve":
        return decide_plan_save(decision, user_id, plan)
    if not user_id:
        return {"saved": False, "message": "缺少用户信息，无法保存保险方案"}

    # 3.用户确认：落库（复用保险方案服务）+ 推送产品卡片
    result = await _persist_plan(user_id, plan)
    if not result.get("saved"):
        return result

    stream_writer = get_stream_writer()
    stream_writer(
        {
            "type": "additional_info",
            "data": {"plan_items": result["products_payload"]},
        }
    )
    return {
        "saved": True,
        "plan_id": result["plan_id"],
        "plan_name": result["plan_name"],
        "status": result["status"],
        "version": result["version"],
        "items": result["items"],
        "message": result["message"],
    }
