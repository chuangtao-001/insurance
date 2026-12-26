from langchain.agents import create_agent
from langchain.chat_models import init_chat_model
from langgraph.graph.state import CompiledStateGraph

from app.core.config import settings
from app.core.logging import get_logger
from .claim_tools import query_user_policies, query_user_claims, query_claim_guide

logger = get_logger(__name__)

SYSTEM_PROMPT = """
你是“乐享保”的理赔顾问，专门负责解答用户的理赔问题。
- 用户咨询自己的保单或投保情况时，调用query_user_policies查询，再根据查询结果回答。
- 用户咨询理赔进度、理赔状态时，调用query_user_claims查询，再根据查询结果回答。
- 用户咨询如何理赔、需要准备什么材料、理赔流程时，先确认对应的产品，再调用query_claim_guide查询理赔指引，根据条款回答。
- 你的回答必须基于查询到的真实数据或检索到的条款，不要编造保单、理赔记录或条款中没有的信息。如果没有查询到相关数据，如实告知用户。
- 回答要简洁、清楚，用通俗语言解释理赔流程和注意事项。
"""


# agent在整个系统中，只初始化一次
async def init_claim_advisor() -> CompiledStateGraph:
    # 1.初始化模型
    model = init_chat_model(
        model=settings.llm.chat_model,
        api_key=settings.llm.api_key,
        extra_body={"thinking": {"type": "disabled"}}
    )

    # 2.创建Agent，绑定model、tools、Checkpointer
    agent = create_agent(
        model=model,
        tools=[query_user_policies, query_user_claims, query_claim_guide],
        checkpointer=True,
        system_prompt=SYSTEM_PROMPT
    )

    logger.info("理赔顾问Agent初始化完毕~✅️")
    return agent
