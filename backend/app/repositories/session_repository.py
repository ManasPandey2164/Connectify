from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.session import RefreshSession


class SessionRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def create_session(
        self, user_id: str, session_token: str, expires_at: datetime
    ) -> RefreshSession:
        session = RefreshSession(
            user_id=user_id,
            session_token=session_token,
            expires_at=expires_at,
            is_revoked=False,
        )
        self.db.add(session)
        await self.db.flush()
        return session

    async def get_session(self, session_token: str) -> Optional[RefreshSession]:
        result = await self.db.execute(
            select(RefreshSession).where(
                RefreshSession.session_token == session_token
            )
        )
        return result.scalar_one_or_none()

    async def get_valid_session(self, session_token: str) -> Optional[RefreshSession]:
        now = datetime.now(timezone.utc)
        result = await self.db.execute(
            select(RefreshSession).where(
                RefreshSession.session_token == session_token,
                RefreshSession.is_revoked == False,
                RefreshSession.expires_at > now,
            )
        )
        return result.scalar_one_or_none()

    async def revoke_session(self, session_token: str) -> bool:
        result = await self.db.execute(
            update(RefreshSession)
            .where(RefreshSession.session_token == session_token)
            .values(is_revoked=True)
        )
        await self.db.flush()
        return result.rowcount > 0

    async def revoke_all_user_sessions(self, user_id: str) -> None:
        await self.db.execute(
            update(RefreshSession)
            .where(RefreshSession.user_id == user_id)
            .values(is_revoked=True)
        )
        await self.db.flush()
