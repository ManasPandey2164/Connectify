from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import func, or_, select
from sqlalchemy.orm import aliased
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.config import settings
from app.core.exceptions import NotFoundError, ValidationError
from app.models.admin import AdminAuditLog
from app.models.chat import Conversation, ConversationParticipant, Message
from app.models.connection import ConnectionRequest, ConnectionStatus, UserContact
from app.models.session import RefreshSession
from app.models.user import User, UserRole
from app.schemas.admin import (
    AdminActivityResponse,
    AdminAuditLogRead,
    AdminOverviewResponse,
    AdminStatsResponse,
    AdminUserDetailResponse,
    AdminUserListResponse,
)
from app.schemas.user import UserRead
from app.websocket.manager import manager


class AdminService:
    def __init__(self, db: AsyncSession):
        self.db = db

    async def get_stats(self) -> AdminStatsResponse:
        # Total users
        total_users_res = await self.db.execute(select(func.count(User.id)))
        total_users = total_users_res.scalar_one() or 0

        # Active users
        active_users_res = await self.db.execute(
            select(func.count(User.id)).where(User.is_active == True)
        )
        active_users = active_users_res.scalar_one() or 0

        # Total connections (UserContact records are bidirectional, each pair is 2 records)
        contacts_res = await self.db.execute(select(func.count(UserContact.id)))
        contacts_count = contacts_res.scalar_one() or 0
        total_connections = contacts_count // 2

        # Pending connection requests
        pending_res = await self.db.execute(
            select(func.count(ConnectionRequest.id)).where(
                ConnectionRequest.status == ConnectionStatus.PENDING.value
            )
        )
        pending_requests = pending_res.scalar_one() or 0

        # Total messages
        messages_res = await self.db.execute(select(func.count(Message.id)))
        total_messages = messages_res.scalar_one() or 0

        # Recent users
        recent_res = await self.db.execute(
            select(User).order_by(User.created_at.desc()).limit(5)
        )
        recent_users_models = recent_res.scalars().all()
        recent_users = [UserRead.model_validate(u) for u in recent_users_models]

        return AdminStatsResponse(
            total_users=total_users,
            active_users=active_users,
            total_connections=total_connections,
            pending_requests=pending_requests,
            total_messages=total_messages,
            recent_users=recent_users,
        )

    async def list_users(
        self,
        search: Optional[str] = None,
        role: Optional[str] = None,
        is_active: Optional[bool] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> AdminUserListResponse:
        query = select(User)

        if search:
            search_pattern = f"%{search.strip().lower()}%"
            query = query.where(
                or_(
                    func.lower(User.name).like(search_pattern),
                    func.lower(User.email).like(search_pattern),
                )
            )

        if role:
            query = query.where(User.role == role)

        if is_active is not None:
            query = query.where(User.is_active == is_active)

        count_query = select(func.count()).select_from(query.subquery())
        total_res = await self.db.execute(count_query)
        total = total_res.scalar_one() or 0

        users_res = await self.db.execute(
            query.order_by(User.created_at.desc()).limit(limit).offset(offset)
        )
        users = [UserRead.model_validate(u) for u in users_res.scalars().all()]

        return AdminUserListResponse(
            users=users,
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_user_detail(self, user_id: str) -> AdminUserDetailResponse:
        res = await self.db.execute(select(User).where(User.id == user_id))
        user = res.scalar_one_or_none()
        if not user:
            raise NotFoundError("User not found")

        # Count contacts
        contacts_res = await self.db.execute(
            select(func.count(UserContact.id)).where(UserContact.user_id == user_id)
        )
        connections_count = contacts_res.scalar_one() or 0

        # Count messages sent
        messages_res = await self.db.execute(
            select(func.count(Message.id)).where(Message.sender_id == user_id)
        )
        messages_count = messages_res.scalar_one() or 0

        # Count conversations
        conv_res = await self.db.execute(
            select(func.count(ConversationParticipant.id)).where(
                ConversationParticipant.user_id == user_id
            )
        )
        conversations_count = conv_res.scalar_one() or 0

        return AdminUserDetailResponse(
            user=UserRead.model_validate(user),
            connections_count=connections_count,
            messages_count=messages_count,
            conversations_count=conversations_count,
        )

    async def update_user_status(
        self, admin_user: User, user_id: str, is_active: bool
    ) -> UserRead:
        res = await self.db.execute(select(User).where(User.id == user_id))
        target_user = res.scalar_one_or_none()
        if not target_user:
            raise NotFoundError("User not found")

        # Prevent deactivating self
        if target_user.id == admin_user.id and not is_active:
            raise ValidationError("Administrators cannot deactivate their own account")

        # Prevent deactivating the last active administrator
        if target_user.role == UserRole.ADMIN.value and not is_active:
            other_admins_res = await self.db.execute(
                select(func.count(User.id)).where(
                    User.role == UserRole.ADMIN.value,
                    User.is_active == True,
                    User.id != target_user.id,
                )
            )
            other_active_admins = other_admins_res.scalar_one() or 0
            if other_active_admins == 0:
                raise ValidationError("Cannot deactivate the last active administrator in the system")

        target_user.is_active = is_active
        action_name = "ACTIVATE_USER" if is_active else "DEACTIVATE_USER"

        # If deactivated, revoke all refresh sessions
        if not is_active:
            sessions_res = await self.db.execute(
                select(RefreshSession).where(RefreshSession.user_id == user_id)
            )
            for sess in sessions_res.scalars().all():
                sess.is_revoked = True

            # Disconnect from active websockets
            if manager.is_online(user_id):
                ws = manager.active_connections.get(user_id)
                if ws:
                    try:
                        await ws.close(code=1008, reason="Account deactivated by administrator")
                    except Exception:
                        pass
                manager.disconnect(user_id)

        # Log audit record
        audit_log = AdminAuditLog(
            admin_id=admin_user.id,
            action=action_name,
            target_user_id=target_user.id,
            details=f"Status set to is_active={is_active} for {target_user.email}",
        )
        self.db.add(audit_log)
        await self.db.commit()

        return UserRead.model_validate(target_user)

    async def update_user_role(
        self, admin_user: User, user_id: str, new_role: str
    ) -> UserRead:
        res = await self.db.execute(select(User).where(User.id == user_id))
        target_user = res.scalar_one_or_none()
        if not target_user:
            raise NotFoundError("User not found")

        # Prevent demoting self
        if target_user.id == admin_user.id and new_role != UserRole.ADMIN.value:
            raise ValidationError("Administrators cannot demote their own admin role")

        # Prevent demoting the last active administrator
        if target_user.role == UserRole.ADMIN.value and new_role != UserRole.ADMIN.value:
            other_admins_res = await self.db.execute(
                select(func.count(User.id)).where(
                    User.role == UserRole.ADMIN.value,
                    User.is_active == True,
                    User.id != target_user.id,
                )
            )
            other_active_admins = other_admins_res.scalar_one() or 0
            if other_active_admins == 0:
                raise ValidationError("Cannot demote the last active administrator in the system")

        old_role = target_user.role
        target_user.role = new_role

        # Log audit record
        audit_log = AdminAuditLog(
            admin_id=admin_user.id,
            action="CHANGE_ROLE",
            target_user_id=target_user.id,
            details=f"Changed role from {old_role} to {new_role} for {target_user.email}",
        )
        self.db.add(audit_log)
        await self.db.commit()

        return UserRead.model_validate(target_user)

    async def get_activity_logs(
        self, limit: int = 50, offset: int = 0
    ) -> AdminActivityResponse:
        count_res = await self.db.execute(select(func.count(AdminAuditLog.id)))
        total = count_res.scalar_one() or 0

        # Efficient single-query retrieval with eager joined user details to eliminate N+1 queries
        AdminUser = aliased(User, name="admin_user")
        TargetUser = aliased(User, name="target_user")

        stmt = (
            select(
                AdminAuditLog,
                AdminUser.name.label("admin_name"),
                AdminUser.email.label("admin_email"),
                TargetUser.name.label("target_user_name"),
                TargetUser.email.label("target_user_email"),
            )
            .outerjoin(AdminUser, AdminAuditLog.admin_id == AdminUser.id)
            .outerjoin(TargetUser, AdminAuditLog.target_user_id == TargetUser.id)
            .order_by(AdminAuditLog.created_at.desc())
            .limit(limit)
            .offset(offset)
        )
        res = await self.db.execute(stmt)
        rows = res.all()

        log_items = []
        for log, admin_name, admin_email, target_user_name, target_user_email in rows:
            log_items.append(
                AdminAuditLogRead(
                    id=log.id,
                    admin_id=log.admin_id,
                    admin_name=admin_name,
                    admin_email=admin_email,
                    action=log.action,
                    target_user_id=log.target_user_id,
                    target_user_name=target_user_name,
                    target_user_email=target_user_email,
                    details=log.details,
                    created_at=log.created_at,
                )
            )

        return AdminActivityResponse(logs=log_items, total=total)

    async def get_overview(self) -> AdminOverviewResponse:
        # Check actual database connectivity
        db_connected = True
        try:
            await self.db.execute(select(1))
        except Exception:
            db_connected = False

        total_users_res = await self.db.execute(select(func.count(User.id)))
        total_users = total_users_res.scalar_one() or 0

        active_users_res = await self.db.execute(
            select(func.count(User.id)).where(User.is_active == True)
        )
        active_users = active_users_res.scalar_one() or 0

        conv_res = await self.db.execute(select(func.count(Conversation.id)))
        total_conversations = conv_res.scalar_one() or 0

        msg_res = await self.db.execute(select(func.count(Message.id)))
        total_messages = msg_res.scalar_one() or 0

        # Extract actual database dialect and driver
        bind = self.db.bind
        dialect_name = bind.dialect.name if bind else settings.DATABASE_URL.split(":")[0]
        driver_name = getattr(bind.dialect, "driver", "") if bind else ""
        db_driver = f"{dialect_name}+{driver_name}" if driver_name else dialect_name

        # Calculate backend process uptime
        from app.main import PROCESS_START_TIME
        now = datetime.now(timezone.utc)
        uptime_seconds = max(0.0, (now - PROCESS_START_TIME).total_seconds())
        hours, remainder = divmod(int(uptime_seconds), 3600)
        minutes, seconds = divmod(remainder, 60)
        uptime_status = f"Operational ({hours}h {minutes}m {seconds}s)"
        status = "Healthy" if db_connected else "Degraded"

        return AdminOverviewResponse(
            status=status,
            environment=settings.ENVIRONMENT,
            database_url_scheme=db_driver,
            active_connections_ws=len(manager.active_connections),
            total_users=total_users,
            active_users=active_users,
            total_conversations=total_conversations,
            total_messages=total_messages,
            uptime_status=uptime_status,
            uptime_seconds=uptime_seconds,
            database_driver=db_driver,
            database_connected=db_connected,
        )

