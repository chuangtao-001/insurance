from pydantic import BaseModel, Field, field_validator


class RegisterRequest(BaseModel):
    """注册请求"""

    username: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=1, max_length=160)
    password: str = Field(min_length=6, max_length=128)

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str) -> str:
        # 邮箱必须包含 @（不引入 email-validator 依赖，做基础校验）
        if "@" not in value:
            raise ValueError("邮箱格式错误")
        return value


class LoginRequest(BaseModel):
    """登录请求"""

    username: str = Field(min_length=1, description="用户名或邮箱")
    password: str = Field(min_length=1)


class UserResponse(BaseModel):
    """用户信息响应"""

    id: int
    username: str
    email: str
    display_name: str | None


class TokenResponse(BaseModel):
    """登录/注册成功的令牌响应"""

    access_token: str
    token_type: str = "Bearer"
    user: UserResponse
