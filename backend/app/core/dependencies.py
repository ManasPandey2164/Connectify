from typing import Optional
from fastapi import Cookie, Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.exceptions import AuthenticationError
from app.core.security import decode_token
from app.db.session import get_db
from app.models.user import User
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository


async def get_current_user_id(
    token_cookie: Optional[str] = Cookie(default=None, alias=settings.COOKIE_NAME),
    authorization: Optional[str] = Header(default=None),
) -> str:
    """
    Extract and verify the authenticated user ID from HTTP-only cookie or Bearer header.
    Never trusts client-supplied user IDs.
    """
    token: Optional[str] = None
    if token_cookie:
        token = token_cookie
    elif authorization and authorization.startswith("Bearer "):
        token = authorization.split(" ")[1].strip()

    if not token:
        raise AuthenticationError("Unauthorized: No token provided")

    payload = decode_token(token)
    if not payload:
        raise AuthenticationError("Unauthorized: Invalid or expired token")

    user_id = payload.get("sub") or payload.get("id")
    if not user_id:
        raise AuthenticationError("Unauthorized: Invalid token payload")

    return str(user_id)


async def get_current_user(
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Dependency that returns the full User SQLAlchemy model for the authenticated user."""
    repo = UserRepository(db)
    user = await repo.get_by_id(user_id)
    if not user or not user.is_active:
        raise AuthenticationError("Unauthorized: User not found or inactive")
    return user
