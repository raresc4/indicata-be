import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.dependencies import CurrentUserDep
from app.core.db import get_session
from app.core.storage import ObjectStore, get_object_store
from app.project.schemas import ProjectCreateDto, ProjectResponseDto, ProjectSummaryDto
from app.project.service import (
    create_project,
    delete_project,
    get_project_summary,
    list_projects,
)

SessionDep = Annotated[AsyncSession, Depends(get_session)]
StoreDep = Annotated[ObjectStore, Depends(get_object_store)]

router = APIRouter(prefix="/projects", tags=["projects"])


@router.post("", response_model=ProjectResponseDto, status_code=201)
async def post_project(data: ProjectCreateDto, session: SessionDep, current_user: CurrentUserDep):
    return await create_project(session, current_user, data)


@router.get("", response_model=list[ProjectSummaryDto])
async def list_user_projects(session: SessionDep, current_user: CurrentUserDep):
    return await list_projects(session, current_user)


@router.get("/{project_id}", response_model=ProjectSummaryDto)
async def get_project(project_id: uuid.UUID, session: SessionDep, current_user: CurrentUserDep):
    return await get_project_summary(session, current_user, project_id)


@router.delete("/{project_id}", status_code=204)
async def remove_project(
    project_id: uuid.UUID,
    session: SessionDep,
    store: StoreDep,
    current_user: CurrentUserDep,
):
    await delete_project(session, store, current_user, project_id)
    return Response(status_code=204)
