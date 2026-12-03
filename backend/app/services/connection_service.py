from typing import List
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.exceptions import NotFoundError, ValidationError, ConflictError
from app.repositories.connection_repository import ConnectionRepository
from app.repositories.user_repository import UserRepository
from app.schemas.connection import ContactItem, RequestItem


class ConnectionService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.conn_repo = ConnectionRepository(db)
        self.user_repo = UserRepository(db)

    async def get_contacts(self, user_id: str) -> List[ContactItem]:
        contacts = await self.conn_repo.get_contacts(user_id)
        return [
            ContactItem(
                id=c.id,
                userId=c.contact_id,
                name=c.contact.name,
                email=c.contact.email,
            )
            for c in contacts
            if c.contact is not None and c.contact.is_active
        ]

    async def get_incoming_requests(self, user_id: str) -> List[RequestItem]:
        requests = await self.conn_repo.get_incoming_requests(user_id)
        return [
            RequestItem(
                id=r.sender_id,
                name=r.sender.name,
                email=r.sender.email,
            )
            for r in requests
            if r.sender is not None
        ]

    async def get_outgoing_requests(self, user_id: str) -> List[RequestItem]:
        requests = await self.conn_repo.get_outgoing_requests(user_id)
        return [
            RequestItem(
                id=r.receiver_id,
                name=r.receiver.name,
                email=r.receiver.email,
            )
            for r in requests
            if r.receiver is not None
        ]

    async def send_request(self, user_id: str, contact_id: str) -> str:
        if user_id == contact_id:
            raise ValidationError("Cannot send connection request to yourself")

        receiver = await self.user_repo.get_by_id(contact_id)
        if not receiver or not receiver.is_active:
            raise NotFoundError("Active user not found")

        # Check if already contacts
        if await self.conn_repo.is_contact(user_id, contact_id):
            return "User already in contacts"

        # Check if pending request already exists
        existing_sent = await self.conn_repo.get_pending_request(user_id, contact_id)
        if existing_sent:
            return "Request already sent"

        # If the other person already sent a request to this user, auto-accept
        existing_incoming = await self.conn_repo.get_pending_request(contact_id, user_id)
        if existing_incoming:
            await self.conn_repo.add_contact_pair(user_id, contact_id)
            await self.conn_repo.delete_pending_request(contact_id, user_id)
            return "Contact added successfully"

        await self.conn_repo.create_request(user_id, contact_id)
        return "Request sent successfully"

    async def accept_request(self, user_id: str, contact_id: str) -> str:
        # contact_id is the sender of the request
        req = await self.conn_repo.get_pending_request(sender_id=contact_id, receiver_id=user_id)
        if not req:
            raise NotFoundError("Contact not found")
        sender = await self.user_repo.get_by_id(contact_id)
        if not sender or not sender.is_active:
            raise NotFoundError("Active contact user not found")

        await self.conn_repo.add_contact_pair(user_id, contact_id)
        await self.conn_repo.delete_pending_request(sender_id=contact_id, receiver_id=user_id)
        return "Contact added successfully"

    async def reject_request(self, user_id: str, contact_id: str) -> str:
        deleted = await self.conn_repo.delete_pending_request(sender_id=contact_id, receiver_id=user_id)
        if not deleted:
            raise NotFoundError("Request not found")
        return "Request removed successfully"

    async def cancel_request(self, user_id: str, contact_id: str) -> str:
        deleted = await self.conn_repo.delete_pending_request(sender_id=user_id, receiver_id=contact_id)
        if not deleted:
            raise NotFoundError("Request not found")
        return "Request removed successfully"

    async def add_user(self, user_id: str, email: str) -> str:
        target_user = await self.user_repo.get_by_email(email)
        if not target_user or not target_user.is_active:
            raise NotFoundError("Active user not found")

        if target_user.id == user_id:
            raise ValidationError("Cannot add yourself")

        if await self.conn_repo.is_contact(user_id, target_user.id):
            return "User already in contacts"

        await self.conn_repo.add_contact_pair(user_id, target_user.id)
        return "User added to contacts"
