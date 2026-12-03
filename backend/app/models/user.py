import uuid
from enum import Enum
from typing import List, TYPE_CHECKING
from sqlalchemy import Boolean, String
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.connection import ConnectionRequest, UserContact
    from app.models.session import RefreshSession


class UserRole(str, Enum):
    USER = "USER"
    ADMIN = "ADMIN"


class User(Base, TimestampMixin):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid.uuid4()),
    )
    email: Mapped[str] = mapped_column(
        String(255),
        unique=True,
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    hashed_password: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False,
    )
    role: Mapped[str] = mapped_column(
        String(20),
        default=UserRole.USER.value,
        server_default=UserRole.USER.value,
        nullable=False,
        index=True,
    )

    # Relationships
    sent_requests: Mapped[List["ConnectionRequest"]] = relationship(
        "ConnectionRequest",
        foreign_keys="ConnectionRequest.sender_id",
        back_populates="sender",
        cascade="all, delete-orphan",
    )
    received_requests: Mapped[List["ConnectionRequest"]] = relationship(
        "ConnectionRequest",
        foreign_keys="ConnectionRequest.receiver_id",
        back_populates="receiver",
        cascade="all, delete-orphan",
    )
    contacts: Mapped[List["UserContact"]] = relationship(
        "UserContact",
        foreign_keys="UserContact.user_id",
        back_populates="user",
        cascade="all, delete-orphan",
    )
    sessions: Mapped[List["RefreshSession"]] = relationship(
        "RefreshSession",
        back_populates="user",
        cascade="all, delete-orphan",
    )
