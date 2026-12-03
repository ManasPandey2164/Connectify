from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.dependencies import get_current_user_id
from app.db.session import get_db
from app.schemas.chat import (
    ConversationRead,
    ConversationsListResponse,
    CreateConversationRequest,
    MessageRead,
    MessagesListResponse,
    ReadReceiptResponse,
    SendMessageRequest,
)
from app.services.chat_service import ChatService

router = APIRouter(tags=["chat"])


@router.get("/conversations", response_model=ConversationsListResponse)
async def get_conversations(
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = ChatService(db)
    return await service.get_conversations(user_id)


@router.post(
    "/conversations",
    response_model=ConversationRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_conversation(
    req: CreateConversationRequest,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = ChatService(db)
    return await service.get_or_create_conversation(user_id, req.contact_id)


@router.get(
    "/conversations/{conversation_id}",
    response_model=ConversationRead,
)
async def get_conversation(
    conversation_id: str,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = ChatService(db)
    return await service.get_conversation(user_id, conversation_id)


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=MessagesListResponse,
)
async def get_messages(
    conversation_id: str,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    before: Optional[datetime] = Query(default=None),
    before_id: Optional[str] = Query(default=None),
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = ChatService(db)
    return await service.get_messages(
        current_user_id=user_id,
        conversation_id=conversation_id,
        limit=limit,
        offset=offset,
        before=before,
        before_id=before_id,
    )


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=MessageRead,
    status_code=status.HTTP_201_CREATED,
)
async def send_message(
    conversation_id: str,
    req: SendMessageRequest,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = ChatService(db)
    return await service.send_message(
        current_user_id=user_id,
        conversation_id=conversation_id,
        content=req.content,
    )


@router.patch(
    "/conversations/{conversation_id}/read",
    response_model=ReadReceiptResponse,
)
async def mark_as_read(
    conversation_id: str,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = ChatService(db)
    read_at = await service.mark_as_read(user_id, conversation_id)
    return ReadReceiptResponse(
        success=True,
        conversation_id=conversation_id,
        read_at=read_at,
    )


@router.delete(
    "/messages/{message_id}",
    response_model=MessageRead,
)
async def delete_message(
    message_id: str,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = ChatService(db)
    return await service.delete_message(user_id, message_id)

