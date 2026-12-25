from app.core.exceptions import ApplicationError


class InvalidCredentials(ApplicationError):
    """用户名/邮箱或密码错误"""

    status_code: int = 401
    code: str = "INVALID_CREDENTIALS"
    message: str = "用户名/邮箱或密码错误"


class UserExists(ApplicationError):
    """用户名或邮箱已存在"""

    status_code: int = 409
    code: str = "USER_EXISTS"
    message: str = "用户名或邮箱已存在"


class Unauthorized(ApplicationError):
    """未认证或令牌无效/过期"""

    status_code: int = 401
    code: str = "UNAUTHORIZED"
    message: str = "Invalid or expired token"
