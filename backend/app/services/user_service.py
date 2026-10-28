from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.exceptions import NotFoundError
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.user import UserRead


class UserService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.user_repo = UserRepository(db)

    async def get_by_id(self, user_id: str) -> UserRead:
        user = await self.user_repo.get_by_id(user_id)
        if not user:
            raise NotFoundError("User not found")
        return UserRead.model_validate(user)

    async def find_by_email(self, email: str) -> UserRead:
        user = await self.user_repo.get_by_email(email)
        if not user:
            # Matches original Express 400 { message: 'User not found' }
            raise NotFoundError("User not found")
        return UserRead.model_validate(user)
