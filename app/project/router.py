from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.dependencies import CurrentUserDep
from app.core.db import get_session
from app.project.schemas import ProjectCreateDto, ProjectResponseDto
from app.project.service import create_project

SessionDep = Annotated[AsyncSession, Depends(get_session)]

router = APIRouter(prefix="/projects", tags=["projects"])


@router.post("", response_model=ProjectResponseDto, status_code=201)
async def post_project(data: ProjectCreateDto, session: SessionDep, current_user: CurrentUserDep):
    return await create_project(session, current_user, data)
