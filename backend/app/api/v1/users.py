from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.dependencies import get_current_user_id
from app.db.session import get_db
from app.schemas.user import FindUserRequest, FindUserResponse, UserDetailResponse
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["users"])


@router.get("/me", response_model=UserDetailResponse)
async def get_current_user_details(
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = UserService(db)
    user_read = await service.get_by_id(user_id)
    return UserDetailResponse(user=user_read)


@router.post("/find", response_model=FindUserResponse)
async def find_user(
    req: FindUserRequest,
    user_id: str = Depends(get_current_user_id),
    db: AsyncSession = Depends(get_db),
):
    service = UserService(db)
    user_read = await service.find_by_email(req.email)
    return FindUserResponse(user=user_read)
