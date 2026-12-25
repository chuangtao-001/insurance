from decimal import Decimal

from langchain.tools import tool
from langgraph.prebuilt import ToolRuntime
from langgraph.config import get_stream_writer
from fastapi.encoders import jsonable_encoder
from langgraph.types import interrupt

from app.infra.database import AsyncSessionFactory
from app.modules.product.models import Product
from app.modules.product.service import ProductService
from app.rag.models import ParentChunk
from app.agents.schemas import InsuranceAgentContext
from app.agents.decisions import decide_plan_save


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


@tool
async def save_insurance_plan(
    plan: dict,
    runtime: ToolRuntime[InsuranceAgentContext],
) -> dict:
    """在用户确认后，保存当前保险推荐方案。

    该工具会先把方案交给用户确认（通过 interrupt 中断流程），
    用户确认后再执行保存。属于有业务影响的操作，不能仅凭模型判断直接保存。

    Args:
        plan: 保险推荐方案，包含方案名称、摘要、被保人画像以及方案项列表等信息。
    """

    # 1.中断执行，把方案发给用户确认
    decision = interrupt(
        {
            "plan": plan,
            "confirm_info": "是否确认保存这份保险推荐方案？",
            "action": ["approve", "reject"],
        }
    )

    # 2.根据用户决策返回保存结果（抽成纯函数，便于单测）
    # 说明：保险方案的持久化由 biz-service 的 `/api/v1/insurance-plans/current` 接口负责，
    # 当前 agent-service 未接入该业务服务，因此这里暂以回传方案 + 用户id 作为落地结果，
    # 待 biz-service 接入后再替换为真正的落库调用（保持与原有逻辑兼容）。
    user_id = runtime.context.user_id
    return decide_plan_save(decision, user_id, plan)
