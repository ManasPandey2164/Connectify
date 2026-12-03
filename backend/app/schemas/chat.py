from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field


class CreateConversationRequest(BaseModel):
    contact_id: str


class SendMessageRequest(BaseModel):
    content: str = Field(..., min_length=1, max_length=5000)


class ParticipantRead(BaseModel):
    id: str
    name: str
    email: str
    is_online: bool = False

    model_config = {"from_attributes": True}


class MessageRead(BaseModel):
    id: str
    conversation_id: str
    sender_id: str
    content: str
    created_at: datetime
    edited_at: Optional[datetime] = None
    deleted_at: Optional[datetime] = None
    is_mine: Optional[bool] = None

    model_config = {"from_attributes": True}


class ConversationRead(BaseModel):
    id: str
    participant: ParticipantRead
    last_message: Optional[MessageRead] = None
    unread_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ConversationsListResponse(BaseModel):
    conversations: List[ConversationRead]


class MessagesListResponse(BaseModel):
    messages: List[MessageRead]
    total: int


class ReadReceiptResponse(BaseModel):
    success: bool = True
    conversation_id: str
    read_at: datetime

