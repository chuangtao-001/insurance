from datetime import datetime, timedelta, timezone

import jwt

from app.core.config import settings

# JWT 算法
ALGORITHM = "HS256"


def create_access_token(user_id: int) -> str:
    """根据用户id签发访问令牌

    Args:
        user_id: 用户id
    Returns:
        JWT 字符串
    """

    # 1.组装payload
    expire = datetime.now(timezone.utc) + timedelta(minutes=settings.auth.jwt_expire_minutes)
    payload = {
        "sub": str(user_id),  # subject，存用户id
        "exp": expire,
        "iat": datetime.now(timezone.utc),
    }

    # 2.签发
    return jwt.encode(payload, settings.auth.jwt_secret, algorithm=ALGORITHM)


def decode_access_token(token: str) -> int:
    """解析访问令牌，返回用户id

    Args:
        token: JWT 字符串
    Returns:
        用户id
    Raises:
        jwt.InvalidTokenError: token 无效或已过期
    """

    payload = jwt.decode(token, settings.auth.jwt_secret, algorithms=[ALGORITHM])
    return int(payload["sub"])
