import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.exceptions import ConflictError, AuthenticationError
from app.core.security import (
    create_access_token,
    decode_token_unverified,
    hash_password,
    needs_rehash,
    verify_password,
)
from app.models.user import User
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import RegisterRequest, LoginRequest
from app.websocket.manager import manager


class AuthService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.user_repo = UserRepository(db)
        self.session_repo = SessionRepository(db)

    async def register(self, req: RegisterRequest) -> User:
        existing = await self.user_repo.get_by_email(req.email)
        if existing:
            raise ConflictError("User with this email already exists")

        hashed_pw = hash_password(req.password)
        user = await self.user_repo.create(
            name=req.name,
            email=req.email,
            hashed_password=hashed_pw,
        )
        return user

    async def login(self, req: LoginRequest) -> Tuple[User, str, str]:
        user = await self.user_repo.get_by_email(req.email)
        if not user or not user.is_active:
            raise AuthenticationError("User does not exist or account is inactive")

        if not verify_password(req.password, user.hashed_password):
            raise AuthenticationError("Invalid password")

        # Transparently upgrade legacy bcrypt hashes to modern Argon2id
        if needs_rehash(user.hashed_password):
            new_hash = hash_password(req.password)
            await self.user_repo.update_password(user, new_hash)

        # Create revocable refresh session
        session_token = secrets.token_urlsafe(32)
        expires_at = datetime.now(timezone.utc) + timedelta(
            days=settings.REFRESH_TOKEN_EXPIRE_DAYS
        )
        await self.session_repo.create_session(user.id, session_token, expires_at)
        await self.db.commit()

        # Create JWT access token
        access_token = create_access_token(
            subject=user.id,
            extra_claims={"name": user.name, "email": user.email, "role": user.role, "sid": session_token},
        )
        return user, access_token, session_token

    async def logout(self, token_or_session: Optional[str]) -> None:
        if not token_or_session:
            return

        sid: Optional[str] = None
        user_id: Optional[str] = None

        # Check if the parameter is a JWT access token
        if "." in token_or_session:
            payload = decode_token_unverified(token_or_session)
            if payload:
                sid = payload.get("sid")
                user_id = str(payload.get("sub") or payload.get("id"))

        if not sid:
            sid = token_or_session

        # Revoke the database session
        await self.session_repo.revoke_session(sid)
        await self.db.commit()

        # Close active WebSocket connection for this session/user
        if user_id and manager.is_online(user_id):
            manager.close_user_session(user_id, sid)

    async def refresh_token(self, refresh_token: str) -> Tuple[User, str, str]:
        if not refresh_token:
            raise AuthenticationError("Refresh token is required")

        session = await self.session_repo.get_session(refresh_token)
        if not session:
            raise AuthenticationError("Invalid refresh session")

        if session.is_revoked:
            raise AuthenticationError("Session has been revoked")

        now = datetime.now(timezone.utc)
        expires_at = session.expires_at if session.expires_at.tzinfo else session.expires_at.replace(tzinfo=timezone.utc)
        if expires_at <= now:
            raise AuthenticationError("Session has expired")

        user = await self.user_repo.get_by_id(session.user_id)
        if not user or not user.is_active:
            raise AuthenticationError("User account is inactive or not found")

        # Invalidate old session to prevent reuse
        await self.session_repo.revoke_session(refresh_token)

        # Issue new session and access token
        new_session_token = secrets.token_urlsafe(32)
        new_expires_at = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
        await self.session_repo.create_session(user.id, new_session_token, new_expires_at)
        await self.db.commit()

        new_access_token = create_access_token(
            subject=user.id,
            extra_claims={"name": user.name, "email": user.email, "role": user.role, "sid": new_session_token},
        )
        return user, new_access_token, new_session_token
