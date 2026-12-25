from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from .exceptions import InvalidCredentials, UserExists
from .models import User
from .schemas import LoginRequest, RegisterRequest, TokenResponse, UserResponse
from .security import create_access_token

logger = get_logger(__name__)

# argon2 密码哈希器，全局只初始化一次
password_hash = PasswordHash.recommended()


def to_user_response(user: User) -> UserResponse:
    """把 User 模型转成响应对象"""
    return UserResponse(
        id=user.id,
        username=user.username,
        email=user.email,
        display_name=user.display_name,
    )


def to_token_response(user: User) -> TokenResponse:
    """生成令牌响应"""
    return TokenResponse(
        access_token=create_access_token(user.id),
        user=to_user_response(user),
    )


class AuthService:

    def __init__(self, session: AsyncSession):
        self.session = session

    async def register(self, request: RegisterRequest) -> TokenResponse:
        """注册新用户，成功后签发令牌"""

        # 1.检查用户名或邮箱是否已存在
        exists = await self.session.scalar(
            select(User).where(
                (User.username == request.username) | (User.email == request.email)
            )
        )
        if exists:
            raise UserExists()

        # 2.创建用户，密码用 argon2 哈希入库
        user = User(
            username=request.username,
            email=request.email,
            password_hash=password_hash.hash(request.password),
            display_name=request.username,
            status="active",
        )
        self.session.add(user)
        await self.session.flush()
        await self.session.refresh(user)

        logger.info(f"新用户注册成功，username={user.username}, id={user.id}")
        return to_token_response(user)

    async def login(self, request: LoginRequest) -> TokenResponse:
        """登录：校验用户名/邮箱 + 密码"""

        # 1.按用户名或邮箱查用户
        user = await self.session.scalar(
            select(User).where(
                (User.username == request.username) | (User.email == request.username)
            )
        )

        # 2.校验用户存在、状态有效、密码正确
        if user is None or user.status != "active":
            raise InvalidCredentials()
        if not password_hash.verify(request.password, user.password_hash):
            raise InvalidCredentials()

        logger.info(f"用户登录成功，username={user.username}, id={user.id}")
        return to_token_response(user)

    async def get_user_by_id(self, user_id: int) -> User | None:
        """按id查询用户"""
        return await self.session.scalar(select(User).where(User.id == user_id))
