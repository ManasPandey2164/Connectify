from datetime import datetime
from typing import Optional
from pydantic import BaseModel, EmailStr, Field, computed_field


class UserBase(BaseModel):
    name: str
    email: EmailStr


class UserRead(UserBase):
    id: str
    is_active: bool = True
    role: str = "USER"
    created_at: Optional[datetime] = None

    @computed_field
    @property
    def _id(self) -> str:
        """Alias for frontend backward compatibility."""
        return self.id

    model_config = {"from_attributes": True}


class UserDetailResponse(BaseModel):
    user: UserRead


class FindUserRequest(BaseModel):
    email: EmailStr
    user_id: Optional[str] = None  # Accepted but ignored for auth; derived from token


class FindUserResponse(BaseModel):
    user: UserRead
