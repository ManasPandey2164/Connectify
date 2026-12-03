from typing import Optional
from fastapi import APIRouter, Cookie, Depends, Header, Response, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.exceptions import AuthenticationError
from app.core.security import decode_token_unverified
from app.db.session import get_db
from app.schemas.auth import (
    RegisterRequest,
    LoginRequest,
    MessageResponse,
    RefreshTokenRequest,
    TokenResponse,
)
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
    authorization: Optional[str] = Header(default=None),
    db: AsyncSession = Depends(get_db),
):
    token: Optional[str] = None
    if authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ")[1].strip()
    elif token_cookie:
        token = token_cookie

    service = AuthService(db)
    await service.logout(token)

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


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(
    response: Response,
    body: Optional[RefreshTokenRequest] = None,
    token_cookie: Optional[str] = Cookie(default=None, alias=settings.COOKIE_NAME),
    authorization: Optional[str] = Header(default=None),
    db: AsyncSession = Depends(get_db),
):
    target_refresh_token: Optional[str] = None
    if body and body.refresh_token:
        target_refresh_token = body.refresh_token
    else:
        # Extract sid from current JWT access token if presented
        token: Optional[str] = None
        if authorization and authorization.startswith("Bearer "):
            token = authorization.split(" ")[1].strip()
        elif token_cookie:
            token = token_cookie

        if token and "." in token:
            payload = decode_token_unverified(token)
            if payload:
                target_refresh_token = payload.get("sid")

    if not target_refresh_token:
        raise AuthenticationError("Refresh token or session identifier is required")

    service = AuthService(db)
    user, new_access_token, new_session_token = await service.refresh_token(target_refresh_token)

    # Set new HTTP-only auth cookie
    cookie_kwargs = {
        "key": settings.COOKIE_NAME,
        "value": new_access_token,
        "httponly": True,
        "secure": settings.COOKIE_SECURE,
        "samesite": settings.COOKIE_SAMESITE,
        "max_age": 24 * 60 * 60,
        "path": "/",
    }
    if settings.COOKIE_DOMAIN:
        cookie_kwargs["domain"] = settings.COOKIE_DOMAIN

    response.set_cookie(**cookie_kwargs)
    return TokenResponse(
        access_token=new_access_token,
        message="Token refreshed successfully",
    )
