from app.core.exceptions import ApplicationError


class PolicyNotFound(ApplicationError):
    """保单不存在或不属于当前用户"""

    status_code: int = 404
    code: str = "POLICY_NOT_FOUND"
    message: str = "保单不存在或不属于当前用户"


class InvalidPolicyStatus(ApplicationError):
    """保单状态筛选值非法"""

    status_code: int = 400
    code: str = "INVALID_POLICY_STATUS"
    message: str = "保单状态筛选值非法"
