from typing import List, Optional, Tuple
from sqlalchemy import and_, or_, select, delete
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.connection import ConnectionRequest, ConnectionStatus, UserContact
from app.models.user import User


class ConnectionRepository:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_contacts(self, user_id: str) -> List[UserContact]:
        """Fetch all contacts for a user with the contact user profile eagerly loaded."""
        result = await self.db.execute(
            select(UserContact)
            .where(UserContact.user_id == user_id)
            .options(selectinload(UserContact.contact))
        )
        return list(result.scalars().all())

    async def is_contact(self, user_id: str, contact_id: str) -> bool:
        result = await self.db.execute(
            select(UserContact).where(
                UserContact.user_id == user_id,
                UserContact.contact_id == contact_id,
            )
        )
        return result.scalar_one_or_none() is not None

    async def add_contact_pair(self, user_id_1: str, user_id_2: str) -> None:
        """Create bidirectional contact records."""
        if not await self.is_contact(user_id_1, user_id_2):
            self.db.add(UserContact(user_id=user_id_1, contact_id=user_id_2))
        if not await self.is_contact(user_id_2, user_id_1):
            self.db.add(UserContact(user_id=user_id_2, contact_id=user_id_1))
        await self.db.flush()

    async def get_incoming_requests(self, user_id: str) -> List[ConnectionRequest]:
        """Fetch all pending incoming requests for a user with sender profile."""
        result = await self.db.execute(
            select(ConnectionRequest)
            .where(
                ConnectionRequest.receiver_id == user_id,
                ConnectionRequest.status == ConnectionStatus.PENDING.value,
            )
            .options(selectinload(ConnectionRequest.sender))
        )
        return list(result.scalars().all())

    async def get_outgoing_requests(self, user_id: str) -> List[ConnectionRequest]:
        """Fetch all pending outgoing requests for a user with receiver profile."""
        result = await self.db.execute(
            select(ConnectionRequest)
            .where(
                ConnectionRequest.sender_id == user_id,
                ConnectionRequest.status == ConnectionStatus.PENDING.value,
            )
            .options(selectinload(ConnectionRequest.receiver))
        )
        return list(result.scalars().all())

    async def get_pending_request(
        self, sender_id: str, receiver_id: str
    ) -> Optional[ConnectionRequest]:
        result = await self.db.execute(
            select(ConnectionRequest).where(
                ConnectionRequest.sender_id == sender_id,
                ConnectionRequest.receiver_id == receiver_id,
                ConnectionRequest.status == ConnectionStatus.PENDING.value,
            )
        )
        return result.scalar_one_or_none()

    async def create_request(self, sender_id: str, receiver_id: str) -> ConnectionRequest:
        req = ConnectionRequest(
            sender_id=sender_id,
            receiver_id=receiver_id,
            status=ConnectionStatus.PENDING.value,
        )
        self.db.add(req)
        await self.db.flush()
        return req

    async def delete_pending_request(self, sender_id: str, receiver_id: str) -> bool:
        result = await self.db.execute(
            delete(ConnectionRequest).where(
                ConnectionRequest.sender_id == sender_id,
                ConnectionRequest.receiver_id == receiver_id,
                ConnectionRequest.status == ConnectionStatus.PENDING.value,
            )
        )
        await self.db.flush()
        return result.rowcount > 0
