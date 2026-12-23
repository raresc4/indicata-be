import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Response, UploadFile
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.dependencies import CurrentUserDep
from app.core.config import get_settings
from app.core.db import get_session, get_session_factory
from app.core.storage import ObjectStore, get_object_store
from app.document.ingestion import SessionFactory, ingest_document
from app.document.schemas import DocumentResponseDto
from app.document.service import (
    delete_document,
    get_document,
    list_documents,
    upload_document,
)
from app.llm.embeddings import Embedder, select_embedder

SessionDep = Annotated[AsyncSession, Depends(get_session)]
StoreDep = Annotated[ObjectStore, Depends(get_object_store)]
SessionFactoryDep = Annotated[SessionFactory, Depends(get_session_factory)]
EmbedderDep = Annotated[Embedder, Depends(select_embedder)]

router = APIRouter(prefix="/projects/{project_id}/documents", tags=["documents"])


@router.post("", response_model=DocumentResponseDto, status_code=202)
async def upload(
    project_id: uuid.UUID,
    file: UploadFile,
    background_tasks: BackgroundTasks,
    session: SessionDep,
    store: StoreDep,
    session_factory: SessionFactoryDep,
    embedder: EmbedderDep,
    current_user: CurrentUserDep,
):
    data = await file.read(get_settings().max_upload_bytes + 1)
    document = await upload_document(
        session, store, current_user, project_id, file.filename, data
    )
    background_tasks.add_task(ingest_document, document.id, session_factory, store, embedder)
    return document


@router.get("", response_model=list[DocumentResponseDto])
async def list_project_documents(
    project_id: uuid.UUID, session: SessionDep, current_user: CurrentUserDep
):
    return await list_documents(session, current_user, project_id)


@router.get("/{document_id}", response_model=DocumentResponseDto)
async def get_project_document(
    project_id: uuid.UUID,
    document_id: uuid.UUID,
    session: SessionDep,
    current_user: CurrentUserDep,
):
    return await get_document(session, current_user, project_id, document_id)


@router.delete("/{document_id}", status_code=204)
async def remove_document(
    project_id: uuid.UUID,
    document_id: uuid.UUID,
    session: SessionDep,
    store: StoreDep,
    current_user: CurrentUserDep,
):
    await delete_document(session, store, current_user, project_id, document_id)
    return Response(status_code=204)
