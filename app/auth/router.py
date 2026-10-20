from fastapi import APIRouter

from app.auth.dependencies import CurrentUserDep
from app.auth.models import UserResponseDto

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/me", response_model=UserResponseDto)
async def get_me(current_user: CurrentUserDep):
    return current_user
