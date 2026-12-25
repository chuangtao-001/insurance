from fastapi.encoders import jsonable_encoder
from langchain.tools import tool
from langgraph.prebuilt import ToolRuntime
from sqlalchemy import select

from app.agents.schemas import InsuranceAgentContext
from app.infra.database import AsyncSessionFactory
from app.modules.claim.models import Claim, Policy


@tool
async def query_user_policies(
    status: str | None = None,
    runtime: ToolRuntime[InsuranceAgentContext] = None,
):
    """查询当前用户的保单列表。当用户咨询自己的保单、投保情况或理赔前置信息时使用。

    Args:
        status: 保单状态，可选值 active（生效中）、expired（已过期）、pending（待生效）、terminated（已终止），不传则查询全部。
    """

    # 1.从运行时上下文获取当前用户id
    user_id = runtime.context.user_id

    async with AsyncSessionFactory() as session:
        # 2.动态组装查询条件
        conditions = [Policy.user_id == user_id]
        if status:
            conditions.append(Policy.status == status)

        # 3.执行查询
        result = await session.scalars(
            select(Policy)
            .where(*conditions)
            .order_by(Policy.effective_at.desc().nullslast())
        )
        policies = result.all()

        # 4.返回给AI，处理成json
        return jsonable_encoder(policies)


@tool
async def query_user_claims(
    status: str | None = None,
    runtime: ToolRuntime[InsuranceAgentContext] = None,
):
    """查询当前用户的理赔记录列表。当用户咨询理赔进度、理赔状态或历史理赔时使用。

    Args:
        status: 理赔状态，可选值 submitted（已提交）、reviewing（审核中）、approved（已通过）、rejected（已拒赔）、paid（已支付），不传则查询全部。
    """

    # 1.从运行时上下文获取当前用户id
    user_id = runtime.context.user_id

    async with AsyncSessionFactory() as session:
        # 2.动态组装查询条件
        conditions = [Claim.user_id == user_id]
        if status:
            conditions.append(Claim.status == status)

        # 3.执行查询
        result = await session.scalars(
            select(Claim)
            .where(*conditions)
            .order_by(Claim.updated_at.desc().nullslast())
        )
        claims = result.all()

        # 4.返回给AI，处理成json
        return jsonable_encoder(claims)


@tool
async def query_claim_guide(
    product_id: int,
):
    """查询指定产品的理赔指引（理赔流程步骤、所需材料和注意事项）。当用户咨询如何理赔、需要准备什么材料时使用。

    Args:
        product_id: 保险产品ID，从保单信息中可以获取。
    """

    # 1.检索该产品的理赔相关条款
    from app.rag import retriever

    chunks = await retriever.retrieve("理赔 申请 材料 流程 报案 保险金", 5, product_id)

    # 2.组装条款原文
    clause_texts = [
        f"section_path: {chunk.section_path}\n content:{chunk.content}"
        for chunk in chunks
        if chunk
    ]

    # 3.返回给AI，由模型根据条款生成理赔指引
    return {
        "product_id": product_id,
        "clauses": clause_texts,
    }
