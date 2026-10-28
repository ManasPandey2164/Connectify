import secrets
from datetime import datetime, timedelta, timezone
from typing import Optional, Tuple
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.exceptions import ConflictError, AuthenticationError
from app.core.security import (
    create_access_token,
    hash_password,
    needs_rehash,
    verify_password,
)
from app.models.user import User
from app.repositories.session_repository import SessionRepository
from app.repositories.user_repository import UserRepository
from app.schemas.auth import RegisterRequest, LoginRequest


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
        if not user:
            raise AuthenticationError("User does not exist")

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

        # Create JWT access token
        access_token = create_access_token(
            subject=user.id,
            extra_claims={"name": user.name, "email": user.email, "sid": session_token},
        )
        return user, access_token, session_token

    async def logout(self, session_token: Optional[str]) -> None:
        if session_token:
            await self.session_repo.revoke_session(session_token)
