from datetime import datetime, timezone
from typing import Optional
from fastapi import Cookie, Depends, Header
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.exceptions import AuthenticationError, ForbiddenError
from app.core.security import decode_token
from app.db.session import get_db
from app.models.user import User, UserRole
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository


async def get_current_user_id(
    token_cookie: Optional[str] = Cookie(default=None, alias=settings.COOKIE_NAME),
    authorization: Optional[str] = Header(default=None),
    db: AsyncSession = Depends(get_db),
) -> str:
    """
    Extract and verify the authenticated user ID from HTTP-only cookie or Bearer header.
    Validates token signature, DB-backed session existence/revocation status, and user active status.
    Never trusts client-supplied user IDs.
    """
    token: Optional[str] = None
    if authorization:
        scheme, _, credentials = authorization.partition(" ")
        if scheme.lower() == "bearer" and credentials.strip():
            token = credentials.strip()
    if not token and token_cookie:
        token = token_cookie

    if not token:
        raise AuthenticationError("Unauthorized: No token provided")

    payload = decode_token(token)
    if not payload or payload.get("type") != "access":
        raise AuthenticationError("Unauthorized: Invalid or expired access token")

    user_id = payload.get("sub") or payload.get("id")
    if not user_id:
        raise AuthenticationError("Unauthorized: Invalid token payload")

    user_id_str = str(user_id)

    # A valid signature alone is insufficient: every access token must map to
    # an active database-backed session so logout/revocation is enforceable.
    sid = payload.get("sid")
    if not sid:
        raise AuthenticationError("Unauthorized: Token is not linked to an active session")

    session_repo = SessionRepository(db)
    session = await session_repo.get_session(str(sid))
    if not session or session.user_id != user_id_str:
        raise AuthenticationError("Unauthorized: Session not found")
    if session.is_revoked:
        raise AuthenticationError("Unauthorized: Session has been revoked")
    now = datetime.now(timezone.utc)
    expires_at = session.expires_at if session.expires_at.tzinfo else session.expires_at.replace(tzinfo=timezone.utc)
    if expires_at <= now:
        raise AuthenticationError("Unauthorized: Session has expired")

    # Validate user exists and is active
    user_repo = UserRepository(db)
    user = await user_repo.get_by_id(user_id_str)
    if not user or not user.is_active:
        raise AuthenticationError("Unauthorized: User not found or inactive")

    return user_id_str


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


async def require_admin(
    current_user: User = Depends(get_current_user),
) -> User:
    """Dependency that ensures the authenticated user has the ADMIN role."""
    if current_user.role != UserRole.ADMIN.value:
        raise ForbiddenError("Forbidden: Administrator privileges required")
    return current_user

