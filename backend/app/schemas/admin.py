from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, Field
from app.schemas.user import UserRead


class AdminStatsResponse(BaseModel):
    total_users: int
    active_users: int
    total_connections: int
    pending_requests: int
    total_messages: int
    recent_users: List[UserRead]


class AdminUserListResponse(BaseModel):
    users: List[UserRead]
    total: int
    limit: int
    offset: int


class AdminUserDetailResponse(BaseModel):
    user: UserRead
    connections_count: int
    messages_count: int
    conversations_count: int


class UpdateUserStatusRequest(BaseModel):
    is_active: bool


class UpdateUserRoleRequest(BaseModel):
    role: str = Field(..., pattern="^(USER|ADMIN)$")


class AdminAuditLogRead(BaseModel):
    id: str
    admin_id: Optional[str] = None
    admin_name: Optional[str] = None
    admin_email: Optional[str] = None
    action: str
    target_user_id: Optional[str] = None
    target_user_name: Optional[str] = None
    target_user_email: Optional[str] = None
    details: Optional[str] = None
    created_at: datetime

    model_config = {"from_attributes": True}


class AdminActivityResponse(BaseModel):
    logs: List[AdminAuditLogRead]
    total: int


class AdminOverviewResponse(BaseModel):
    status: str
    environment: str
    database_url_scheme: str
    active_connections_ws: int
    total_users: int
    total_conversations: int
    total_messages: int
    uptime_status: str
    active_users: int = 0
    uptime_seconds: float = 0.0
    database_driver: str = ""
    database_connected: bool = True

