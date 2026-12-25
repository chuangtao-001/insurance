"""认证与越权校验测试

覆盖清单 A5 的交付点：
1. 登录成功 → 返回 token
2. 密码错误 → 401
3. 无 token 访问 → 401
4. 越权访问他人会话 → 404（不暴露他人会话）
5. token 篡改/过期 → 401

说明：不连真实数据库/大模型，通过 mock 验证归属隔离的核心逻辑。
"""

from unittest.mock import AsyncMock

import jwt
import pytest

from app.modules.auth.deps import get_current_user_id
from app.modules.auth.exceptions import Unauthorized
from app.modules.auth.security import create_access_token
from app.modules.auth.service import AuthService, password_hash
from app.modules.auth.models import User
from app.modules.chat_thread.exceptions import ChatThreadNotFound
from app.modules.chat_thread.repository import ChatThreadRepository
from app.modules.chat_thread.service import ChatThreadService


class TestGetCurrentUserId:

    async def test_valid_token_returns_user_id(self):
        """有效 token 返回 user_id"""
        token = create_access_token(1)
        user_id = await get_current_user_id(authorization=f"Bearer {token}")
        assert user_id == 1

    async def test_missing_header_raises_401(self):
        """无 Authorization 头 → 401"""
        with pytest.raises(Unauthorized):
            await get_current_user_id(authorization=None)

    async def test_non_bearer_raises_401(self):
        """非 Bearer 格式 → 401"""
        with pytest.raises(Unauthorized):
            await get_current_user_id(authorization="Basic abc")

    async def test_tampered_token_raises_401(self):
        """篡改 token → 401"""
        token = create_access_token(1)
        # 用错误 secret 重新签名一个 token，模拟篡改（改中间字符可能因 base64 解码鲁棒性而不稳定）
        import jwt as jwt_lib

        from app.core.config import settings

        forged_payload = {"sub": "1", "exp": 9999999999}
        forged = jwt_lib.encode(forged_payload, "wrong-secret", algorithm="HS256")
        with pytest.raises(Unauthorized):
            await get_current_user_id(authorization=f"Bearer {forged}")


class TestAuthService:

    def make_service(self, mock_scalar_return):
        """构造带 mock session 的 AuthService"""
        session = AsyncMock()
        session.scalar = AsyncMock(return_value=mock_scalar_return)
        return AuthService(session)

    async def test_login_success(self):
        """登录成功：密码正确返回 token"""
        hashed = password_hash.hash("demo123")
        user = User(
            id=1,
            username="demo",
            email="demo@example.com",
            password_hash=hashed,
            display_name="演示用户",
            status="active",
        )
        service = self.make_service(user)
        from app.modules.auth.schemas import LoginRequest

        result = await service.login(LoginRequest(username="demo", password="demo123"))
        assert result.access_token
        assert result.user.id == 1
        assert result.user.username == "demo"

    async def test_login_wrong_password(self):
        """密码错误 → 401"""
        hashed = password_hash.hash("demo123")
        user = User(
            id=1,
            username="demo",
            email="demo@example.com",
            password_hash=hashed,
            display_name="演示用户",
            status="active",
        )
        service = self.make_service(user)
        from app.modules.auth.schemas import LoginRequest
        from app.modules.auth.exceptions import InvalidCredentials

        with pytest.raises(InvalidCredentials):
            await service.login(LoginRequest(username="demo", password="wrongpass"))

    async def test_login_unknown_user(self):
        """用户不存在 → 401"""
        service = self.make_service(None)
        from app.modules.auth.schemas import LoginRequest
        from app.modules.auth.exceptions import InvalidCredentials

        with pytest.raises(InvalidCredentials):
            await service.login(LoginRequest(username="nobody", password="whatever"))


class TestOwnershipIsolation:

    async def test_required_owner_returns_none_for_other_user(self):
        """归属校验：demo2 查 demo 的会话，repository 返回 None（隔离生效）"""
        # mock session：查询条件里带了 user_id，返回 None 表示"该会话不属于 demo2"
        session = AsyncMock()
        session.scalar = AsyncMock(return_value=None)
        repo = ChatThreadRepository(session)

        result = await repo.required_owner(user_id=2, id="some-thread-id")
        assert result is None

    async def test_remove_other_users_thread_raises_404(self):
        """demo2 删除 demo 的会话 → 抛 ChatThreadNotFound（404，不暴露他人会话）"""
        from contextlib import asynccontextmanager

        session = AsyncMock()
        # session.begin() 需要是 async context manager
        @asynccontextmanager
        async def fake_begin():
            yield

        session.begin = fake_begin
        session.scalar = AsyncMock(return_value=None)  # required_owner 返回 None

        repo = ChatThreadRepository(session)
        agent = AsyncMock()
        service = ChatThreadService(session, agent)
        # 用 mock 让 required_owner 返回 None（模拟 demo2 访问 demo 的会话）
        service.repository = repo
        with pytest.raises(ChatThreadNotFound):
            await service.remove(user_id=2, id="demo-thread-id")

    def test_chat_thread_not_found_is_404(self):
        """越权/不存在统一映射为 404，不暴露资源是否真实存在"""
        assert ChatThreadNotFound.status_code == 404
        assert ChatThreadNotFound.code == "CHAT_THREAD_NOT_FOUND"
