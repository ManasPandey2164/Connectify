from datetime import datetime, timezone
from typing import List, Optional, Tuple
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.chat import Conversation, ConversationParticipant, Message


class ChatRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_conversation_by_direct_key(
        self, direct_key: str
    ) -> Optional[Conversation]:
        res = await self.db.execute(
            select(Conversation).where(Conversation.direct_key == direct_key)
        )
        return res.scalar_one_or_none()

    async def find_conversation_between(
        self, user_a_id: str, user_b_id: str
    ) -> Optional[Conversation]:
        # First check canonical direct_key
        u_sorted = sorted([user_a_id, user_b_id])
        direct_key = f"{u_sorted[0]}:{u_sorted[1]}"
        conv = await self.get_conversation_by_direct_key(direct_key)
        if conv:
            return conv

        # Fallback for legacy conversations created before direct_key
        subq_a = select(ConversationParticipant.conversation_id).where(
            ConversationParticipant.user_id == user_a_id
        )
        query = (
            select(Conversation)
            .join(
                ConversationParticipant,
                Conversation.id == ConversationParticipant.conversation_id,
            )
            .where(
                ConversationParticipant.user_id == user_b_id,
                Conversation.id.in_(subq_a),
            )
        )
        res = await self.db.execute(query)
        conv = res.scalar_one_or_none()
        if conv and not conv.direct_key:
            conv.direct_key = direct_key
            await self.db.flush()
        return conv

    async def create_conversation(
        self, user_a_id: str, user_b_id: str, direct_key: Optional[str] = None
    ) -> Conversation:
        if not direct_key:
            u_sorted = sorted([user_a_id, user_b_id])
            direct_key = f"{u_sorted[0]}:{u_sorted[1]}"

        now = datetime.now(timezone.utc)
        conv = Conversation(direct_key=direct_key, created_at=now, updated_at=now)
        self.db.add(conv)
        await self.db.flush()

        part_a = ConversationParticipant(
            conversation_id=conv.id,
            user_id=user_a_id,
            joined_at=now,
            last_read_at=now,
        )
        part_b = ConversationParticipant(
            conversation_id=conv.id,
            user_id=user_b_id,
            joined_at=now,
            last_read_at=None,
        )
        self.db.add_all([part_a, part_b])
        await self.db.flush()
        return conv

    async def get_conversation_by_id(
        self, conversation_id: str
    ) -> Optional[Conversation]:
        res = await self.db.execute(
            select(Conversation).where(Conversation.id == conversation_id)
        )
        return res.scalar_one_or_none()

    async def get_participant(
        self, conversation_id: str, user_id: str
    ) -> Optional[ConversationParticipant]:
        res = await self.db.execute(
            select(ConversationParticipant).where(
                ConversationParticipant.conversation_id == conversation_id,
                ConversationParticipant.user_id == user_id,
            )
        )
        return res.scalar_one_or_none()

    async def get_other_participant(
        self, conversation_id: str, current_user_id: str
    ) -> Optional[ConversationParticipant]:
        res = await self.db.execute(
            select(ConversationParticipant).where(
                ConversationParticipant.conversation_id == conversation_id,
                ConversationParticipant.user_id != current_user_id,
            )
        )
        return res.scalar_one_or_none()

    async def get_user_conversations(
        self, user_id: str
    ) -> List[Conversation]:
        query = (
            select(Conversation)
            .join(
                ConversationParticipant,
                Conversation.id == ConversationParticipant.conversation_id,
            )
            .where(ConversationParticipant.user_id == user_id)
            .order_by(Conversation.updated_at.desc())
        )
        res = await self.db.execute(query)
        return list(res.scalars().all())

    async def get_unread_count(
        self, conversation_id: str, user_id: str, last_read_at: Optional[datetime]
    ) -> int:
        query = select(func.count(Message.id)).where(
            Message.conversation_id == conversation_id,
            Message.sender_id != user_id,
            Message.deleted_at.is_(None),
        )
        if last_read_at is not None:
            query = query.where(Message.created_at > last_read_at)

        res = await self.db.execute(query)
        return res.scalar_one() or 0

    async def get_last_message(
        self, conversation_id: str
    ) -> Optional[Message]:
        query = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at.desc(), Message.id.desc())
            .limit(1)
        )
        res = await self.db.execute(query)
        return res.scalar_one_or_none()

    async def get_messages(
        self,
        conversation_id: str,
        limit: int = 50,
        offset: int = 0,
        before: Optional[datetime] = None,
        before_id: Optional[str] = None,
    ) -> Tuple[List[Message], int]:
        count_q = select(func.count(Message.id)).where(
            Message.conversation_id == conversation_id
        )
        total_res = await self.db.execute(count_q)
        total = total_res.scalar_one() or 0

        query = select(Message).where(Message.conversation_id == conversation_id)
        if before is not None:
            # Composite cursor prevents messages with identical timestamps from being skipped.
            cursor_filter = Message.created_at < before
            if before_id:
                cursor_filter = or_(
                    Message.created_at < before,
                    and_(Message.created_at == before, Message.id < before_id),
                )
            query = (
                query.where(cursor_filter)
                .order_by(Message.created_at.desc(), Message.id.desc())
                .limit(limit)
                .offset(offset)
            )
            res = await self.db.execute(query)
            messages = list(reversed(res.scalars().all()))
            return messages, total

        if offset == 0:
            # Initial page: fetch the most recent `limit` messages in chronological order
            query = (
                query.order_by(Message.created_at.desc(), Message.id.desc())
                .limit(limit)
            )
            res = await self.db.execute(query)
            messages = list(reversed(res.scalars().all()))
            return messages, total

        # Standard forward offset pagination with stable secondary ordering
        query = (
            query.order_by(Message.created_at.asc(), Message.id.asc())
            .limit(limit)
            .offset(offset)
        )
        res = await self.db.execute(query)
        return list(res.scalars().all()), total

    async def create_message(
        self, conversation_id: str, sender_id: str, content: str
    ) -> Message:
        now = datetime.now(timezone.utc)
        message = Message(
            conversation_id=conversation_id,
            sender_id=sender_id,
            content=content,
            created_at=now,
        )
        self.db.add(message)

        # Update conversation updated_at
        conv = await self.get_conversation_by_id(conversation_id)
        if conv:
            conv.updated_at = now

        await self.db.flush()
        return message

    async def mark_as_read(
        self, conversation_id: str, user_id: str
    ) -> datetime:
        now = datetime.now(timezone.utc)
        participant = await self.get_participant(conversation_id, user_id)
        if participant:
            participant.last_read_at = now
            await self.db.flush()
        return now

    async def get_message_by_id(self, message_id: str) -> Optional[Message]:
        res = await self.db.execute(select(Message).where(Message.id == message_id))
        return res.scalar_one_or_none()

    async def delete_message(self, message: Message) -> Message:
        message.deleted_at = datetime.now(timezone.utc)
        await self.db.flush()
        return message

