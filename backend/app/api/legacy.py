from typing import Optional
from fastapi import APIRouter, Cookie, Depends, Header, Response, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.dependencies import get_current_user_id
from app.core.exceptions import AuthenticationError
from app.core.security import decode_token_unverified
from app.db.session import get_db
from app.schemas.auth import (
    LoginRequest,
    MessageResponse,
    RefreshTokenRequest,
    RegisterRequest,
    TokenResponse,
)
from app.schemas.connection import (
    AddUserRequest,
    ContactActionRequest,
    ContactsListResponse,
    RequestsListResponse,
)
from app.schemas.user import FindUserRequest, FindUserResponse, UserDetailResponse
from app.services.auth_service import AuthService
from app.services.connection_service import ConnectionService
from app.services.user_service import UserService

router = APIRouter(tags=["legacy-compat"])


# Auth legacy endpoints
@router.post("/register", status_code=status.HTTP_201_CREATED)
async def legacy_register(
    req: RegisterRequest,
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    await service.register(req)
    return {"message": "User created successfully"}


@router.post("/login")
async def legacy_login(
    req: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    service = AuthService(db)
    user, access_token, session_token = await service.login(req)

    cookie_kwargs = {
        "key": settings.COOKIE_NAME,
        "value": access_token,
        "httponly": True,
        "secure": settings.COOKIE_SECURE,
        "samesite": settings.COOKIE_SAMESITE,
        "max_age": 24 * 60 * 60,
        "path": "/",
    }
    if settings.COOKIE_DOMAIN:
        cookie_kwargs["domain"] = settings.COOKIE_DOMAIN

    response.set_cookie(**cookie_kwargs)
    return {"message": "Login successful", "token": access_token}


@router.post("/logout")
async def legacy_logout(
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
    return {"message": "Logout successful"}


@router.post("/refresh")
async def legacy_refresh(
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
    return {"message": "Token refreshed successfully", "token": new_access_token}


# User legacy endpoints
@router.get("/getuserdetails", response_model=UserDetailResponse)
async def legacy_get_user_details(
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = UserService(db)
    user_read = await service.get_by_id(user_id)
    return UserDetailResponse(user=user_read)


@router.post("/finduser", response_model=FindUserResponse)
async def legacy_find_user(
    req: FindUserRequest,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = UserService(db)
    user_read = await service.find_by_email(req.email)
    return FindUserResponse(user=user_read)


# Contact legacy endpoints
@router.get("/getcontacts", response_model=ContactsListResponse)
async def legacy_get_contacts(
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = ConnectionService(db)
    contacts = await service.get_contacts(user_id)
    return ContactsListResponse(contacts=contacts)


@router.post("/adduser", response_model=MessageResponse)
async def legacy_add_user(
    req: AddUserRequest,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = ConnectionService(db)
    msg = await service.add_user(user_id, req.email)
    return MessageResponse(message=msg)


# Request legacy endpoints
@router.get("/request/incoming", response_model=RequestsListResponse)
async def legacy_incoming_requests(
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = ConnectionService(db)
    requests = await service.get_incoming_requests(user_id)
    return RequestsListResponse(contacts=requests)


@router.get("/request/outgoing", response_model=RequestsListResponse)
async def legacy_outgoing_requests(
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = ConnectionService(db)
    requests = await service.get_outgoing_requests(user_id)
    return RequestsListResponse(contacts=requests)


@router.post("/request/send", response_model=MessageResponse)
async def legacy_send_request(
    req: ContactActionRequest,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = ConnectionService(db)
    msg = await service.send_request(user_id, req.contact_id)
    return MessageResponse(message=msg)


@router.post("/request/accept", response_model=MessageResponse)
async def legacy_accept_request(
    req: ContactActionRequest,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = ConnectionService(db)
    msg = await service.accept_request(user_id, req.contact_id)
    return MessageResponse(message=msg)


@router.post("/request/reject", response_model=MessageResponse)
async def legacy_reject_request(
    req: ContactActionRequest,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = ConnectionService(db)
    msg = await service.reject_request(user_id, req.contact_id)
    return MessageResponse(message=msg)


@router.post("/request/cancle", response_model=MessageResponse)
@router.post("/request/cancel", response_model=MessageResponse)
async def legacy_cancel_request(
    req: ContactActionRequest,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = ConnectionService(db)
    msg = await service.cancel_request(user_id, req.contact_id)
    return MessageResponse(message=msg)
