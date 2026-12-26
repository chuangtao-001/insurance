from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.infra.database import get_session
from app.modules.auth.deps import get_current_user_id
from .schemas import (
    InsurancePlanListResponse,
    InsurancePlanResponse,
    InsurancePlanUpsertRequest,
)
from .service import InsurancePlanService

router = APIRouter(prefix="/api/v1/insurance-plans", tags=["保险方案与投保接口"])


def get_plan_service(session: AsyncSession = Depends(get_session)) -> InsurancePlanService:
    return InsurancePlanService(session)


@router.get("", response_model=InsurancePlanListResponse)
async def list_plans(
    user_id: Annotated[int, Depends(get_current_user_id)],
    service: InsurancePlanService = Depends(get_plan_service),
):
    """查询当前用户保存的全部保险方案"""

    return InsurancePlanListResponse(items=await service.list_plans(user_id))


# 注意：/current 必须定义在 /{plan_id} 之前，否则会被 UUID 路径参数抢先匹配
@router.get("/current", response_model=InsurancePlanResponse)
async def get_current_plan(
    user_id: Annotated[int, Depends(get_current_user_id)],
    service: InsurancePlanService = Depends(get_plan_service),
):
    """查询当前用户最近使用且尚未全部投保的保险方案"""

    return await service.get_current(user_id)


@router.put("/current", response_model=InsurancePlanResponse)
async def save_current_plan(
    request: InsurancePlanUpsertRequest,
    user_id: Annotated[int, Depends(get_current_user_id)],
    service: InsurancePlanService = Depends(get_plan_service),
):
    """创建或更新当前用户的保险方案及方案项"""

    return await service.upsert_current(user_id, request)


@router.get("/{plan_id}", response_model=InsurancePlanResponse)
async def get_plan(
    plan_id: UUID,
    user_id: Annotated[int, Depends(get_current_user_id)],
    service: InsurancePlanService = Depends(get_plan_service),
):
    """按 ID 查询当前用户的保险方案详情"""

    return await service.get_plan(user_id, plan_id)


@router.patch("/{plan_id}/items/{item_id}/insured", response_model=InsurancePlanResponse)
async def mark_item_insured(
    plan_id: UUID,
    item_id: UUID,
    user_id: Annotated[int, Depends(get_current_user_id)],
    service: InsurancePlanService = Depends(get_plan_service),
):
    """把指定方案项标记为已投保，并同步生成教学保单（演示接口，幂等）"""

    return await service.mark_item_insured(user_id, plan_id, item_id)
