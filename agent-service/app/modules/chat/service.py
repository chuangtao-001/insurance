import asyncio
from collections import defaultdict

from fastapi.sse import ServerSentEvent
from langchain.messages import HumanMessage
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.graph.state import CompiledStateGraph
from langgraph.types import Command
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.schemas import AdditionalInfo
from app.core.logging import get_logger
from app.modules.chat_thread.repository import ChatThreadRepository
from app.modules.chat_thread.exceptions import ChatThreadNotFound
from .schema import ChatRequest

logger = get_logger(__name__)

# 工具调用中断时，补写给模型的占位内容
TOOL_CALL_ABORTED = "工具调用未完成或已中断，未获取到任何结果。"

# 每个会话（thread）一把异步锁，防止同一会话的并发请求互相覆盖 checkpoint
# 说明：ChatService 是每请求新建的实例，因此锁必须放在模块级共享，而不是实例属性。
_thread_locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)


class ChatService:

    def __init__(self, session: AsyncSession, agent: CompiledStateGraph):
        self.agent = agent
        self.repository = ChatThreadRepository(session)

    async def _repair_orphan_tool_calls(self, config: dict) -> None:
        """修复悬空的工具调用：AI消息声明了tool_calls，却缺少对应的ToolMessage

        产生原因：上一轮模型已输出工具调用并写入checkpoint，但工具执行被中断
        （客户端断开、服务重启、工具异常等），导致模型接口因消息不完整报400。
        """
        state = await self.agent.aget_state(config)
        messages = (state.values or {}).get("messages", [])
        if not messages:
            return

        # 1.收集全部工具调用id，以及已返回结果的工具调用id
        call_ids = {
            call["id"]
            for message in messages
            if isinstance(message, AIMessage)
            for call in message.tool_calls
        }
        responded_ids = {
            message.tool_call_id
            for message in messages
            if isinstance(message, ToolMessage)
        }

        # 2.缺失结果的工具调用，逐个补一条工具消息
        orphan_ids = call_ids - responded_ids
        if not orphan_ids:
            return

        logger.warning(
            f"检测到{len(orphan_ids)}个未响应的工具调用，自动补全：{orphan_ids}"
        )
        await self.agent.aupdate_state(
            config,
            {
                "messages": [
                    ToolMessage(content=TOOL_CALL_ABORTED, tool_call_id=call_id)
                    for call_id in orphan_ids
                ]
            },
            as_node="route",  # 补写消息视为路由节点产出，下一轮仍从入口重新开始
        )

    async def chat_stream(self, user_id: int, request: ChatRequest):
        """实现Agent流式对话的函数"""

        # 0.对同一会话加锁，防止并发请求互相覆盖 checkpoint
        # （例如前端快速连点导致同一消息重复提交，进而把 tool_calls 与 tool 结果拆散，触发模型 400）
        lock = _thread_locks[request.thread_id]
        async with lock:
            async for sse in self._chat_stream_impl(user_id, request):
                yield sse

    async def _chat_stream_impl(self, user_id: int, request: ChatRequest):
        """chat_stream 的实际实现，外层已用 per-thread 锁包裹"""

        # 1.校验，判断当前thread_id是否属于当前用户
        chat_thread = await self.repository.required_owner(user_id, request.thread_id)
        if not chat_thread:
            # 指定会话不属于当前用户
            raise ChatThreadNotFound()

        # 2.组织输入
        # 2.1.携带 decision 表示用户对上一次 interrupt 的答复，走续跑流程
        # 2.2.否则作为新一轮用户消息，正常进入主Graph
        if request.decision:
            _input = Command(resume=request.decision)
        else:
            _input = {"messages": [HumanMessage(request.message)]}

        # 3.组织config，实现会话记忆
        config = {"configurable": {"thread_id": request.thread_id}}

        # 4.修复历史中悬空的工具调用，避免模型接口拒绝请求
        await self._repair_orphan_tool_calls(config)

        # 5.调用Agent，通过 context 注入 user_id，供工具通过 runtime.context 读取
        stream = await self.agent.astream_events(
            _input,
            config,
            version="v3",
            context={"user_id": user_id},
        )

        # 6.记录最终AI消息id和引用信息，流结束后写入State
        final_message_id: str | None = None
        additional_info: AdditionalInfo = {}

        # 7.处理事件流
        async for event in stream:
            method = event['method']
            # 7.1.消息事件：逐字流式输出文本
            if method == 'messages':
                data = event['params']['data'][0]
                if isinstance(data, AIMessage):
                    # 记录最终AI消息id，用于把引用信息按消息id关联持久化
                    if data.id:
                        final_message_id = data.id
                    yield ServerSentEvent(data=data.text, event="message")
                elif data.get('delta') and data['delta'].get('text'):
                    yield ServerSentEvent(data=data['delta'].get('text'), event="message")

            # 7.2.自定义事件：条款引用片段，实时发送给前端并缓存用于持久化
            elif method == 'custom':
                data = event["params"]["data"]
                if isinstance(data, dict) and data.get("type") == "additional_info":
                    additional_info = data.get("data", {})
                    yield ServerSentEvent(data=additional_info, event="additional_info")

        # 8.读取中断事件（如方案确认），转发给前端
        interrupts = await stream.interrupts()
        for item in interrupts:
            yield ServerSentEvent(data=item.value, event="interrupt")

        # 9.流结束后，把引用信息持久化到State（按AI消息id关联）
        if final_message_id and additional_info:
            await self.agent.aupdate_state(
                config,
                {"additional_info": {final_message_id: additional_info}}
            )

        yield ServerSentEvent(data="END", event="done")
