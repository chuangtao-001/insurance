from app.core.exceptions import ApplicationError


class InsurancePlanNotFound(ApplicationError):
    """保险方案不存在或不属于当前用户"""

    status_code: int = 404
    code: str = "INSURANCE_PLAN_NOT_FOUND"
    message: str = "当前保险方案不存在 或者 不属于当前用户"


class PlanItemNotFound(ApplicationError):
    """方案项不存在或不属于指定方案"""

    status_code: int = 404
    code: str = "PLAN_ITEM_NOT_FOUND"
    message: str = "方案项不存在 或者 不属于指定方案"


class PlanItemAlreadyInsured(ApplicationError):
    """方案项已完成投保"""

    status_code: int = 400
    code: str = "PLAN_ITEM_ALREADY_INSURED"
    message: str = "该方案项已完成投保，无需重复投保"


class InvalidPlanRequest(ApplicationError):
    """保险方案请求参数不合法"""

    status_code: int = 400
    code: str = "INVALID_PLAN_REQUEST"
    message: str = "保险方案请求参数不合法"

    def __init__(self, message: str | None = None):
        if message:
            self.message = message
        super().__init__(self.message)
