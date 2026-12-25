from typing import Annotated

import jwt
from fastapi import Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.infra.database import get_session
from .exceptions import Unauthorized
from .security import decode_access_token

logger = get_logger(__name__)


async def get_current_user_id(
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
) -> int:
    """FastAPI 依赖：从 Authorization: Bearer <token> 解析用户id

    Raises:
        Unauthorized: 缺少令牌、令牌无效或已过期
    """

    # 1.校验 Authorization 头格式
    if not authorization or not authorization.startswith("Bearer "):
        raise Unauthorized()

    token = authorization.removeprefix("Bearer ").strip()
    if not token:
        raise Unauthorized()

    # 2.解析令牌，失败统一抛 401
    try:
        user_id = decode_access_token(token)
    except jwt.InvalidTokenError:
        logger.warning("令牌无效或已过期")
        raise Unauthorized()

    return user_id
