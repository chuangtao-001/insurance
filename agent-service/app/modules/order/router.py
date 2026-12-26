from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.infra.database import get_session
from app.modules.auth.deps import get_current_user_id
from .schemas import (
    OrderCreateRequest,
    OrderDetailResponse,
    OrderListResponse,
    OrderResponse,
    PayOrderRequest,
    PayOrderResponse,
)
from .service import OrderService

router = APIRouter(prefix="/api/v1/orders", tags=["投保订单与支付接口"])


def get_order_service(session: AsyncSession = Depends(get_session)) -> OrderService:
    return OrderService(session)


@router.post("", response_model=OrderResponse)
async def create_order(
    request: OrderCreateRequest,
    user_id: Annotated[int, Depends(get_current_user_id)],
    service: OrderService = Depends(get_order_service),
):
    """创建投保订单（待支付），支持 idempotency_key 幂等提交"""

    return await service.create_order(user_id, request)


@router.get("", response_model=OrderListResponse)
async def list_orders(
    user_id: Annotated[int, Depends(get_current_user_id)],
    service: OrderService = Depends(get_order_service),
):
    """查询当前用户的投保订单列表"""

    return OrderListResponse(items=await service.list_orders(user_id))


@router.get("/{order_id}", response_model=OrderDetailResponse)
async def get_order(
    order_id: UUID,
    user_id: Annotated[int, Depends(get_current_user_id)],
    service: OrderService = Depends(get_order_service),
):
    """查询当前用户的订单详情（含已签发保单）"""

    return await service.get_order(user_id, order_id)


@router.post("/{order_id}/pay", response_model=PayOrderResponse)
async def pay_order(
    order_id: UUID,
    user_id: Annotated[int, Depends(get_current_user_id)],
    payload: PayOrderRequest | None = Body(default=None),
    service: OrderService = Depends(get_order_service),
):
    """模拟支付并出单（幂等：重复支付不会重复签发保单）"""

    payment_method = payload.payment_method if payload else "mock_wechat"
    return await service.pay_order(user_id, order_id, payment_method)


@router.post("/{order_id}/cancel", response_model=OrderDetailResponse)
async def cancel_order(
    order_id: UUID,
    user_id: Annotated[int, Depends(get_current_user_id)],
    service: OrderService = Depends(get_order_service),
):
    """取消待支付订单（已支付/已出单订单不可取消）"""

    return await service.cancel_order(user_id, order_id)
