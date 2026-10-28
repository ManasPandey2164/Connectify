from typing import Optional
from fastapi import APIRouter, Cookie, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.db.session import get_db
from app.schemas.auth import RegisterRequest, LoginRequest, MessageResponse, TokenResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    response_model=MessageResponse,
)
async def register(
    req: RegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    await service.register(req)
    return MessageResponse(message="User created successfully")


@router.post("/login", response_model=TokenResponse)
async def login(
    req: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    user, access_token, session_token = await service.login(req)

    # Set HTTP-only auth cookie
    cookie_kwargs = {
        "key": settings.COOKIE_NAME,
        "value": access_token,
        "httponly": True,
        "secure": settings.COOKIE_SECURE,
        "samesite": settings.COOKIE_SAMESITE,
        "max_age": 24 * 60 * 60,  # 24 hours
        "path": "/",
    }
    if settings.COOKIE_DOMAIN:
        cookie_kwargs["domain"] = settings.COOKIE_DOMAIN

    response.set_cookie(**cookie_kwargs)
    return TokenResponse(
        access_token=access_token,
        message="Login successful",
    )


@router.post("/logout", response_model=MessageResponse)
async def logout(
    response: Response,
    token_cookie: Optional[str] = Cookie(default=None, alias=settings.COOKIE_NAME),
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    await service.logout(token_cookie)

    cookie_kwargs = {
        "key": settings.COOKIE_NAME,
        "path": "/",
        "httponly": True,
        "secure": settings.COOKIE_SECURE,
        "samesite": settings.COOKIE_SAMESITE,
    }
    if settings.COOKIE_DOMAIN:
        cookie_kwargs["domain"] = settings.COOKIE_DOMAIN

    response.delete_cookie(**cookie_kwargs)
    return MessageResponse(message="Logout successful")
