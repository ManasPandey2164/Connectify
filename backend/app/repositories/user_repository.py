from typing import Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.user import User


class UserRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_by_id(self, user_id: str) -> Optional[User]:
        result = await self.db.execute(select(User).where(User.id == user_id))
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> Optional[User]:
        normalized_email = email.strip().lower()
        result = await self.db.execute(select(User).where(User.email == normalized_email))
        return result.scalar_one_or_none()

    async def create(self, name: str, email: str, hashed_password: str) -> User:
        normalized_email = email.strip().lower()
        user = User(
            name=name.strip(),
            email=normalized_email,
            hashed_password=hashed_password,
            is_active=True,
        )
        self.db.add(user)
        await self.db.flush()
        return user

    async def update_password(self, user: User, new_hashed_password: str) -> None:
        user.hashed_password = new_hashed_password
        await self.db.flush()
