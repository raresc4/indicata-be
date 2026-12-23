import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.dependencies import CurrentUserDep
from app.core.db import get_session
from app.llm.embeddings import Embedder, select_embedder
from app.indicator.schemas import (
    IndicatorDetailDto,
    IndicatorResponseDto,
    IndicatorVersionCurrentDto,
    IndicatorVersionUpdateDto,
)
from app.indicator.service import (
    create_indicator_version,
    generate_indicator,
    get_indicator_detail,
    get_indicator_version,
    list_project_indicators,
    save_indicator_version,
)

SessionDep = Annotated[AsyncSession, Depends(get_session)]
EmbedderDep = Annotated[Embedder, Depends(select_embedder)]

router = APIRouter(prefix="/projects/{project_id}/indicators", tags=["indicators"])


@router.get("", response_model=list[IndicatorResponseDto])
async def get_indicators_from_project(
    project_id: uuid.UUID, session: SessionDep, current_user: CurrentUserDep
):
    return await list_project_indicators(session, current_user, project_id)


@router.get("/{indicator_id}", response_model=IndicatorDetailDto)
async def get_indicator(
    project_id: uuid.UUID,
    indicator_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUserDep,
):
    return await get_indicator_detail(session, current_user, project_id, indicator_id)


@router.get(
    "/{indicator_id}/versions/{version_id}",
    response_model=IndicatorVersionCurrentDto,
)
async def get_version(
    project_id: uuid.UUID,
    indicator_id: uuid.UUID,
    version_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUserDep,
):
    return await get_indicator_version(
        session, current_user, project_id, indicator_id, version_id
    )


@router.post("/{indicator_id}/versions", response_model=IndicatorDetailDto)
async def create_version(
    project_id: uuid.UUID,
    indicator_id: uuid.UUID,
    body: IndicatorVersionUpdateDto,
    session: SessionDep,
    current_user: CurrentUserDep,
):
    return await create_indicator_version(
        session, current_user, project_id, indicator_id, body.content
    )


@router.put(
    "/{indicator_id}/versions/{version_id}",
    response_model=IndicatorDetailDto,
)
async def save_version(
    project_id: uuid.UUID,
    indicator_id: uuid.UUID,
    version_id: uuid.UUID,
    body: IndicatorVersionUpdateDto,
    session: SessionDep,
    current_user: CurrentUserDep,
):
    return await save_indicator_version(
        session, current_user, project_id, indicator_id, version_id, body.content
    )


@router.post("/{indicator_id}/generate", response_model=IndicatorDetailDto)
async def generate(
    project_id: uuid.UUID,
    indicator_id: uuid.UUID,
    session: SessionDep,
    embedder: EmbedderDep,
    current_user: CurrentUserDep,
):
    return await generate_indicator(session, embedder, current_user, project_id, indicator_id)
