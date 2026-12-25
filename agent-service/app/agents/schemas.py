from typing import Annotated, Any, Literal

from langgraph.graph import MessagesState
from pydantic import BaseModel, Field

# 路由意图常量
Intent = Literal[
    "chitchat",
    "recommendation_plan",
    "claim",
    "human_handoff",
    "fallback",
]


class RouteResult(BaseModel):
    """意图识别结果"""

    intent: Intent = Field(description="本轮消息应该进入的工作流")
    reason: str = Field(description="判断该意图的理由")


# 引用信息：记录某条AI回答所引用的条款来源片段
AdditionalInfo = dict[str, Any]


def merge_additional_info(
    left: dict[str, AdditionalInfo],
    right: dict[str, AdditionalInfo],
) -> dict[str, AdditionalInfo]:
    """按AI消息id合并引用信息（字典合并Reducer）

    外层字典的key是AI消息id，value是该消息使用的引用信息。
    用于在不同轮次的工具调用之间累积引用信息，避免覆盖历史记录。
    """
    if not left:
        return right
    merged = dict(left)
    merged.update(right)
    return merged


class InsuranceAgentContext(BaseModel):
    """保险顾问主Graph的运行时上下文

    通过context_schema注入，供子Agent的工具在运行时读取，
    例如当前请求对应的业务用户id（用于方案保存等有业务影响的操作）。
    """

    user_id: int | None = Field(default=None, description="当前请求对应的业务用户id")


class InsuranceAgentState(MessagesState):
    """保险顾问主Graph状态"""

    previous_workflow: Intent          # 上一轮对话激活的工作流
    active_workflow: Intent            # 本轮对话激活的工作流
    additional_info: Annotated[        # 记录AI回答中的引用来源信息（key=AI消息id）
        dict[str, AdditionalInfo],
        merge_additional_info,
    ]
