from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.dependencies import get_current_user_id
from app.db.session import get_db
from app.schemas.auth import MessageResponse
from app.schemas.connection import (
    AddUserRequest,
    ContactActionRequest,
    ContactsListResponse,
    RequestsListResponse,
)
from app.services.connection_service import ConnectionService

router = APIRouter(prefix="/connections", tags=["connections"])


@router.get("/contacts", response_model=ContactsListResponse)
async def get_contacts(
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = ConnectionService(db)
    contacts = await service.get_contacts(user_id)
    return ContactsListResponse(contacts=contacts)


@router.get("/incoming", response_model=RequestsListResponse)
async def get_incoming_requests(
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = ConnectionService(db)
    requests = await service.get_incoming_requests(user_id)
    return RequestsListResponse(contacts=requests)


@router.get("/outgoing", response_model=RequestsListResponse)
async def get_outgoing_requests(
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = ConnectionService(db)
    requests = await service.get_outgoing_requests(user_id)
    return RequestsListResponse(contacts=requests)


@router.post("/request", response_model=MessageResponse)
async def send_request(
    req: ContactActionRequest,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = ConnectionService(db)
    msg = await service.send_request(user_id, req.contact_id)
    return MessageResponse(message=msg)


@router.post("/accept", response_model=MessageResponse)
async def accept_request(
    req: ContactActionRequest,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = ConnectionService(db)
    msg = await service.accept_request(user_id, req.contact_id)
    return MessageResponse(message=msg)


@router.post("/reject", response_model=MessageResponse)
async def reject_request(
    req: ContactActionRequest,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = ConnectionService(db)
    msg = await service.reject_request(user_id, req.contact_id)
    return MessageResponse(message=msg)


@router.post("/cancel", response_model=MessageResponse)
async def cancel_request(
    req: ContactActionRequest,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = ConnectionService(db)
    msg = await service.cancel_request(user_id, req.contact_id)
    return MessageResponse(message=msg)


@router.post("/add", response_model=MessageResponse)
async def add_user(
    req: AddUserRequest,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = ConnectionService(db)
    msg = await service.add_user(user_id, req.email)
    return MessageResponse(message=msg)
