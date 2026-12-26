import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends
from fastapi.responses import StreamingResponse
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.dependencies import CurrentUserDep
from app.core.config import get_settings
from app.core.db import get_session, get_session_factory
from app.document.ingestion import SessionFactory
from app.job.runner import run_generation_batch
from app.job.schemas import GenerationBatchDto
from app.job.service import (
    get_generation_batch,
    open_generation_events,
    start_generation_batch,
)
from app.llm.embeddings import Embedder, select_embedder

SessionDep = Annotated[AsyncSession, Depends(get_session)]
SessionFactoryDep = Annotated[SessionFactory, Depends(get_session_factory)]
EmbedderDep = Annotated[Embedder, Depends(select_embedder)]

router = APIRouter(
    prefix="/projects/{project_id}/indicators/generate-all", tags=["generation"]
)


@router.post("", response_model=GenerationBatchDto, status_code=202)
async def start(
    project_id: uuid.UUID,
    background_tasks: BackgroundTasks,
    session: SessionDep,
    session_factory: SessionFactoryDep,
    embedder: EmbedderDep,
    current_user: CurrentUserDep,
):
    batch = await start_generation_batch(session, current_user, project_id)
    background_tasks.add_task(run_generation_batch, batch.batch_id, session_factory, embedder)
    return batch


@router.get("/events")
async def events(
    project_id: uuid.UUID,
    session: SessionDep,
    session_factory: SessionFactoryDep,
    current_user: CurrentUserDep,
):
    stream = await open_generation_events(
        session,
        session_factory,
        current_user,
        project_id,
        get_settings().generation_events_poll_seconds,
    )
    return StreamingResponse(
        stream,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@router.get("", response_model=GenerationBatchDto | None)
async def current_batch(
    project_id: uuid.UUID, session: SessionDep, current_user: CurrentUserDep
):
    return await get_generation_batch(session, current_user, project_id)
