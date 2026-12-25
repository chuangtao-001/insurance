from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.infra.database import get_session
from .schemas import LoginRequest, RegisterRequest, TokenResponse
from .service import AuthService

router = APIRouter(prefix="/api/v1/auth", tags=["认证接口"])


def get_auth_service(session: AsyncSession = Depends(get_session)):
    return AuthService(session)


@router.post("/register", response_model=TokenResponse)
async def register(
    request: RegisterRequest,
    service: AuthService = Depends(get_auth_service),
):
    """注册新用户"""

    async with service.session.begin():
        return await service.register(request)


@router.post("/login", response_model=TokenResponse)
async def login(
    request: LoginRequest,
    service: AuthService = Depends(get_auth_service),
):
    """登录"""

    return await service.login(request)
