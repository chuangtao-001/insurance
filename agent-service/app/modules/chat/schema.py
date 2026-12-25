from typing import Any
from uuid import UUID

from pydantic import Field, BaseModel

class ChatRequest(BaseModel):
    """基础对话请求"""

    thread_id: UUID
    message: str | None = Field(default=None, min_length=1)
    # 用户对上一次中断（如方案确认）的答复，携带该字段时走 Command(resume) 续跑流程
    decision: dict[str, Any] | None = None