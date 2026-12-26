from app.core.exceptions import ApplicationError


class OrderNotFound(ApplicationError):
    """订单不存在或不属于当前用户"""

    status_code: int = 404
    code: str = "ORDER_NOT_FOUND"
    message: str = "订单不存在或不属于当前用户"


class OrderNotPayable(ApplicationError):
    """订单当前状态不允许支付或取消"""

    status_code: int = 400
    code: str = "ORDER_NOT_PAYABLE"
    message: str = "订单当前状态不允许该操作"

    def __init__(self, message: str | None = None):
        if message:
            self.message = message
        super().__init__(self.message)


class InvalidPaymentMethod(ApplicationError):
    """不支持的支付方式"""

    status_code: int = 400
    code: str = "INVALID_PAYMENT_METHOD"
    message: str = "不支持的支付方式"

    def __init__(self, message: str | None = None):
        if message:
            self.message = message
        super().__init__(self.message)


class InvalidOrderRequest(ApplicationError):
    """下单参数不合法"""

    status_code: int = 400
    code: str = "INVALID_ORDER_REQUEST"
    message: str = "下单参数不合法"

    def __init__(self, message: str | None = None):
        if message:
            self.message = message
        super().__init__(self.message)


class IdempotencyConflict(ApplicationError):
    """同一幂等键被用于不同的下单内容"""

    status_code: int = 409
    code: str = "IDEMPOTENCY_CONFLICT"
    message: str = "幂等键已被用于不同的下单内容"


class ProductNotFound(ApplicationError):
    """产品不存在或已下架"""

    status_code: int = 404
    code: str = "PRODUCT_NOT_FOUND"
    message: str = "产品不存在或已下架"
