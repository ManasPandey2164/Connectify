from typing import List, Optional
from pydantic import BaseModel, EmailStr, computed_field


class ContactItem(BaseModel):
    id: str
    userId: str
    name: str
    email: Optional[str] = None

    @computed_field
    @property
    def _id(self) -> str:
        return self.id

    model_config = {"from_attributes": True}


class RequestItem(BaseModel):
    id: str  # Contact user's ID
    name: str
    email: str

    @computed_field
    @property
    def _id(self) -> str:
        return self.id

    @computed_field
    @property
    def userId(self) -> str:
        return self.id

    model_config = {"from_attributes": True}


class ContactsListResponse(BaseModel):
    contacts: List[ContactItem]


class RequestsListResponse(BaseModel):
    contacts: List[RequestItem]


class ContactActionRequest(BaseModel):
    contact_id: str
    user_id: Optional[str] = None  # Accepted for legacy compatibility, derived from token


class AddUserRequest(BaseModel):
    email: EmailStr
    user_id: Optional[str] = None
