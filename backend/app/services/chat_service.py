import asyncio
from datetime import datetime
from typing import List, Optional
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.exceptions import ForbiddenError, NotFoundError, ValidationError
from app.models.chat import Conversation, Message
from app.repositories.chat_repository import ChatRepository
from app.repositories.connection_repository import ConnectionRepository
from app.repositories.user_repository import UserRepository
from app.schemas.chat import (
    ConversationRead,
    ConversationsListResponse,
    MessageRead,
    MessagesListResponse,
    ParticipantRead,
)
from app.websocket.manager import manager


_conv_creation_lock = asyncio.Lock()


class ChatService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.chat_repo = ChatRepository(db)
        self.user_repo = UserRepository(db)
        self.conn_repo = ConnectionRepository(db)

    async def get_or_create_conversation(
        self, current_user_id: str, contact_id: str
    ) -> ConversationRead:
        if current_user_id == contact_id:
            raise ValidationError("Cannot create a conversation with yourself")

        # Verify target contact exists
        contact_user = await self.user_repo.get_by_id(contact_id)
        if not contact_user or not contact_user.is_active:
            raise NotFoundError("Active contact user not found")

        # Verify they are accepted contacts
        are_contacts = await self.conn_repo.is_contact(current_user_id, contact_id)
        if not are_contacts:
            raise ForbiddenError("Cannot start conversation with non-contact")

        u_sorted = sorted([current_user_id, contact_id])
        direct_key = f"{u_sorted[0]}:{u_sorted[1]}"

        # Check if conversation already exists between the two
        existing_conv = await self.chat_repo.get_conversation_by_direct_key(direct_key)
        if not existing_conv:
            existing_conv = await self.chat_repo.find_conversation_between(
                current_user_id, contact_id
            )
        if existing_conv:
            return await self._format_conversation(existing_conv, current_user_id)

        # Concurrency protection using double-checked locking and database unique constraint
        async with _conv_creation_lock:
            existing_conv = await self.chat_repo.get_conversation_by_direct_key(direct_key)
            if not existing_conv:
                existing_conv = await self.chat_repo.find_conversation_between(
                    current_user_id, contact_id
                )
            if existing_conv:
                return await self._format_conversation(existing_conv, current_user_id)

            try:
                new_conv = await self.chat_repo.create_conversation(
                    current_user_id, contact_id, direct_key=direct_key
                )
                await self.db.commit()
                return await self._format_conversation(new_conv, current_user_id)
            except IntegrityError:
                await self.db.rollback()
                existing_conv = await self.chat_repo.get_conversation_by_direct_key(direct_key)
                if not existing_conv:
                    existing_conv = await self.chat_repo.find_conversation_between(
                        current_user_id, contact_id
                    )
                if existing_conv:
                    return await self._format_conversation(existing_conv, current_user_id)
                raise

    async def get_conversations(self, current_user_id: str) -> ConversationsListResponse:
        conv_models = await self.chat_repo.get_user_conversations(current_user_id)
        formatted: List[ConversationRead] = []
        for conv in conv_models:
            formatted_conv = await self._format_conversation(conv, current_user_id)
            formatted.append(formatted_conv)

        return ConversationsListResponse(conversations=formatted)

    async def get_conversation(
        self, current_user_id: str, conversation_id: str
    ) -> ConversationRead:
        conv = await self.chat_repo.get_conversation_by_id(conversation_id)
        if not conv:
            raise NotFoundError("Conversation not found")

        # Verify membership
        part = await self.chat_repo.get_participant(conversation_id, current_user_id)
        if not part:
            raise ForbiddenError("You are not a participant in this conversation")

        return await self._format_conversation(conv, current_user_id)

    async def get_messages(
        self,
        current_user_id: str,
        conversation_id: str,
        limit: int = 50,
        offset: int = 0,
        before: Optional[datetime] = None,
        before_id: Optional[str] = None,
    ) -> MessagesListResponse:
        part = await self.chat_repo.get_participant(conversation_id, current_user_id)
        if not part:
            raise ForbiddenError("You are not a participant in this conversation")

        messages, total = await self.chat_repo.get_messages(
            conversation_id=conversation_id,
            limit=limit,
            offset=offset,
            before=before,
            before_id=before_id,
        )

        read_messages = []
        for msg in messages:
            read_messages.append(
                MessageRead(
                    id=msg.id,
                    conversation_id=msg.conversation_id,
                    sender_id=msg.sender_id,
                    content=msg.content if not msg.deleted_at else "This message was deleted",
                    created_at=msg.created_at,
                    edited_at=msg.edited_at,
                    deleted_at=msg.deleted_at,
                    is_mine=(msg.sender_id == current_user_id),
                )
            )

        return MessagesListResponse(messages=read_messages, total=total)

    async def send_message(
        self, current_user_id: str, conversation_id: str, content: str
    ) -> MessageRead:
        if not content or not content.strip():
            raise ValidationError("Message content cannot be empty")

        part = await self.chat_repo.get_participant(conversation_id, current_user_id)
        if not part:
            raise ForbiddenError("You are not a participant in this conversation")

        other_part = await self.chat_repo.get_other_participant(
            conversation_id, current_user_id
        )
        if not other_part:
            raise ValidationError("Invalid conversation participants")

        # Verify sender and recipient are still contacts
        are_contacts = await self.conn_repo.is_contact(
            current_user_id, other_part.user_id
        )
        if not are_contacts:
            raise ForbiddenError("Cannot send message to a non-contact")

        message = await self.chat_repo.create_message(
            conversation_id=conversation_id,
            sender_id=current_user_id,
            content=content.strip(),
        )

        # Update sender's last_read_at
        await self.chat_repo.mark_as_read(conversation_id, current_user_id)

        # Commit message to database BEFORE any real-time delivery or acknowledgement broadcast
        await self.db.commit()

        msg_read = MessageRead(
            id=message.id,
            conversation_id=message.conversation_id,
            sender_id=message.sender_id,
            content=message.content,
            created_at=message.created_at,
            edited_at=message.edited_at,
            deleted_at=message.deleted_at,
            is_mine=True,
        )

        # Real-time WebSocket delivery after successful database persistence
        other_user_id = other_part.user_id
        if manager.is_online(other_user_id):
            delivered = await manager.send_json(
                other_user_id,
                {
                    "type": "chat.message",
                    "conversation_id": conversation_id,
                    "message": {
                        "id": message.id,
                        "conversation_id": message.conversation_id,
                        "sender_id": message.sender_id,
                        "content": message.content,
                        "created_at": message.created_at.isoformat(),
                        "is_mine": False,
                    },
                },
            )
            if delivered:
                # Notify sender of real-time delivery
                await manager.send_json(
                    current_user_id,
                    {
                        "type": "chat.message_delivered",
                        "conversation_id": conversation_id,
                        "message_id": message.id,
                    },
                )

        return msg_read

    async def mark_as_read(
        self, current_user_id: str, conversation_id: str
    ) -> datetime:
        part = await self.chat_repo.get_participant(conversation_id, current_user_id)
        if not part:
            raise ForbiddenError("You are not a participant in this conversation")

        read_at = await self.chat_repo.mark_as_read(conversation_id, current_user_id)
        # Commit read state to database before notifying peers
        await self.db.commit()

        # Notify other participant if online
        other_part = await self.chat_repo.get_other_participant(
            conversation_id, current_user_id
        )
        if other_part and manager.is_online(other_part.user_id):
            await manager.send_json(
                other_part.user_id,
                {
                    "type": "chat.message_read",
                    "conversation_id": conversation_id,
                    "reader_id": current_user_id,
                    "read_at": read_at.isoformat(),
                },
            )

        return read_at

    async def delete_message(
        self, current_user_id: str, message_id: str
    ) -> MessageRead:
        message = await self.chat_repo.get_message_by_id(message_id)
        if not message:
            raise NotFoundError("Message not found")

        if message.sender_id != current_user_id:
            raise ForbiddenError("Only the sender can delete this message")

        if message.deleted_at is not None:
            # Already deleted
            pass
        else:
            await self.chat_repo.delete_message(message)
            await self.db.commit()

        other_part = await self.chat_repo.get_other_participant(
            message.conversation_id, current_user_id
        )
        if other_part and manager.is_online(other_part.user_id):
            await manager.send_json(
                other_part.user_id,
                {
                    "type": "chat.message_deleted",
                    "conversation_id": message.conversation_id,
                    "message_id": message.id,
                },
            )

        return MessageRead(
            id=message.id,
            conversation_id=message.conversation_id,
            sender_id=message.sender_id,
            content="This message was deleted",
            created_at=message.created_at,
            edited_at=message.edited_at,
            deleted_at=message.deleted_at,
            is_mine=True,
        )

    async def _format_conversation(
        self, conv: Conversation, current_user_id: str
    ) -> ConversationRead:
        # Find other participant
        other_part = await self.chat_repo.get_other_participant(
            conv.id, current_user_id
        )
        current_part = await self.chat_repo.get_participant(
            conv.id, current_user_id
        )

        other_user = None
        if other_part:
            other_user = await self.user_repo.get_by_id(other_part.user_id)

        participant_read = ParticipantRead(
            id=other_user.id if other_user else "",
            name=other_user.name if other_user else "Unknown User",
            email=other_user.email if other_user else "",
            is_online=manager.is_online(other_user.id) if other_user else False,
        )

        # Last message
        last_msg = await self.chat_repo.get_last_message(conv.id)
        last_msg_read = None
        if last_msg:
            last_msg_read = MessageRead(
                id=last_msg.id,
                conversation_id=last_msg.conversation_id,
                sender_id=last_msg.sender_id,
                content=last_msg.content if not last_msg.deleted_at else "This message was deleted",
                created_at=last_msg.created_at,
                edited_at=last_msg.edited_at,
                deleted_at=last_msg.deleted_at,
                is_mine=(last_msg.sender_id == current_user_id),
            )

        # Unread count
        last_read_at = current_part.last_read_at if current_part else None
        unread_count = await self.chat_repo.get_unread_count(
            conv.id, current_user_id, last_read_at
        )

        return ConversationRead(
            id=conv.id,
            participant=participant_read,
            last_message=last_msg_read,
            unread_count=unread_count,
            created_at=conv.created_at,
            updated_at=conv.updated_at,
        )

