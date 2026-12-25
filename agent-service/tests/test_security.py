"""JWT 编解码与密码哈希的单元测试（纯逻辑，不连外部依赖）"""

import time

import jwt
import pytest

from app.core.config import settings
from app.modules.auth.security import create_access_token, decode_access_token
from app.modules.auth.service import password_hash


class TestJwtToken:

    def test_create_and_decode(self):
        """签发后能正确解出 user_id"""
        token = create_access_token(42)
        assert decode_access_token(token) == 42

    def test_token_contains_exp(self):
        """token 里包含过期时间"""
        token = create_access_token(1)
        payload = jwt.decode(token, settings.auth.jwt_secret, algorithms=["HS256"])
        assert "exp" in payload
        assert "sub" in payload

    def test_tampered_token_rejected(self):
        """篡改 token（错误 secret 签名）应解析失败"""
        forged = jwt.encode({"sub": "1", "exp": 9999999999}, "wrong-secret", algorithm="HS256")
        with pytest.raises(jwt.InvalidTokenError):
            decode_access_token(forged)

    def test_expired_token_rejected(self):
        """过期 token 应解析失败"""
        # 手动构造一个已过期的 token
        import datetime

        now = datetime.datetime.now(datetime.timezone.utc)
        expired_payload = {
            "sub": "1",
            "exp": now - datetime.timedelta(minutes=1),
            "iat": now - datetime.timedelta(minutes=120),
        }
        token = jwt.encode(expired_payload, settings.auth.jwt_secret, algorithm="HS256")
        with pytest.raises(jwt.ExpiredSignatureError):
            decode_access_token(token)


class TestPasswordHash:

    def test_hash_and_verify(self):
        """哈希后能验证通过"""
        hashed = password_hash.hash("demo123")
        assert password_hash.verify("demo123", hashed)

    def test_wrong_password_rejected(self):
        """错误密码验证失败"""
        hashed = password_hash.hash("demo123")
        assert not password_hash.verify("wrong", hashed)

    def test_hash_is_salted(self):
        """相同密码两次哈希结果不同（带盐）"""
        h1 = password_hash.hash("demo123")
        h2 = password_hash.hash("demo123")
        assert h1 != h2
