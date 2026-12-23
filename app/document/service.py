import hashlib
import logging
import re
import uuid
from pathlib import PurePath
from urllib.parse import unquote

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.models import User
from app.core.config import get_settings
from app.core.exceptions import (
    ConflictError,
    InvalidInputError,
    NotFoundError,
    PayloadTooLargeError,
    ProviderError,
)
from app.core.storage import DOCUMENTS_BUCKET, ObjectStore
from app.document.models import Document, DocumentChunk, DocumentStatus, SourceType
from app.document.schemas import DocumentResponseDto
from app.indicator.models import IndicatorVersionSource
from app.project.access import load_owned_project

log = logging.getLogger(__name__)

PDF_MIME_TYPE = "application/pdf"
PDF_SIGNATURE = b"%PDF-"
PDF_SIGNATURE_WINDOW = 1024
DEFAULT_FILENAME = "document.pdf"
STORAGE_NAME_MAX_CHARS = 120
UNSAFE_NAME_CHARS = re.compile(r"[^\w.\-]+")
TITLE_SEPARATORS = re.compile(r"[_\-\s]+")


def clean_filename(filename: str | None) -> str:
    name = PurePath((filename or "").replace("\\", "/")).name.strip()
    return name or DEFAULT_FILENAME


def title_from_filename(filename: str) -> str:
    stem = unquote(clean_filename(filename))
    stem = re.sub(r"\.pdf(\.md)?$", "", stem, flags=re.IGNORECASE)
    return TITLE_SEPARATORS.sub(" ", stem).strip() or "Document"


def storage_key(project_id: uuid.UUID, document_id: uuid.UUID, filename: str) -> str:
    safe = UNSAFE_NAME_CHARS.sub("_", clean_filename(filename))[:STORAGE_NAME_MAX_CHARS]
    return f"{project_id}/{document_id}/{safe}"


def to_dto(document: Document, chunk_count: int) -> DocumentResponseDto:
    return DocumentResponseDto(
        id=document.id,
        project_id=document.project_id,
        title=document.title,
        filename=document.filename,
        source_type=document.source_type,
        mime_type=document.mime_type,
        status=document.status,
        error=document.error,
        chunk_count=chunk_count,
        created_at=document.created_at,
    )


def validate_pdf_upload(data: bytes) -> None:
    if len(data) > get_settings().max_upload_bytes:
        raise PayloadTooLargeError("The file is larger than the upload limit")
    if PDF_SIGNATURE not in data[:PDF_SIGNATURE_WINDOW]:
        raise InvalidInputError("Only PDF files are accepted")


async def upload_document(
    session: AsyncSession,
    store: ObjectStore,
    current_user: User,
    project_id: uuid.UUID,
    filename: str | None,
    data: bytes,
) -> DocumentResponseDto:
    project = await load_owned_project(session, current_user, project_id)
    validate_pdf_upload(data)

    digest = hashlib.sha256(data).hexdigest()
    duplicate = await session.exec(
        select(Document.id).where(
            Document.project_id == project.id, Document.sha256 == digest
        )
    )
    if duplicate.first() is not None:
        raise ConflictError("This document was already uploaded to the project")

    name = clean_filename(filename)
    document = Document(
        project_id=project.id,
        source_type=SourceType.upload,
        filename=name,
        title=title_from_filename(name),
        mime_type=PDF_MIME_TYPE,
        sha256=digest,
        status=DocumentStatus.pending,
    )
    document.storage_path = storage_key(project.id, document.id, name)

    await store.put(DOCUMENTS_BUCKET, document.storage_path, data, PDF_MIME_TYPE)
    session.add(document)
    try:
        await session.commit()
    except IntegrityError as error:
        await session.rollback()
        await discard_object(store, document.storage_path)
        raise ConflictError("This document was already uploaded to the project") from error
    return to_dto(document, 0)


async def list_documents(
    session: AsyncSession, current_user: User, project_id: uuid.UUID
) -> list[DocumentResponseDto]:
    project = await load_owned_project(session, current_user, project_id)
    result = await session.exec(
        select(Document, func.count(DocumentChunk.id))
        .join(DocumentChunk, DocumentChunk.document_id == Document.id, isouter=True)
        .where(Document.project_id == project.id)
        .group_by(Document.id)
        .order_by(Document.created_at.desc())
    )
    return [to_dto(document, count) for document, count in result.all()]


async def get_document(
    session: AsyncSession,
    current_user: User,
    project_id: uuid.UUID,
    document_id: uuid.UUID,
) -> DocumentResponseDto:
    document = await load_project_document(session, current_user, project_id, document_id)
    count = await session.exec(
        select(func.count(DocumentChunk.id)).where(DocumentChunk.document_id == document.id)
    )
    return to_dto(document, count.one())


async def delete_document(
    session: AsyncSession,
    store: ObjectStore,
    current_user: User,
    project_id: uuid.UUID,
    document_id: uuid.UUID,
) -> None:
    document = await load_project_document(session, current_user, project_id, document_id)
    await reject_if_cited(session, document.id)
    storage_path = document.storage_path
    await session.delete(document)
    await session.commit()
    if storage_path:
        await discard_object(store, storage_path)


async def reject_if_cited(session: AsyncSession, document_id: uuid.UUID) -> None:
    result = await session.exec(
        select(func.count(IndicatorVersionSource.version_id)).where(
            IndicatorVersionSource.document_id == document_id
        )
    )
    cited_by = result.one()
    if cited_by > 0:
        noun = "indicator version" if cited_by == 1 else "indicator versions"
        raise ConflictError(
            f"This document is cited by {cited_by} {noun} and cannot be deleted"
        )


async def require_processed_documents(session: AsyncSession, project_id: uuid.UUID) -> None:
    result = await session.exec(
        select(Document.id)
        .where(Document.project_id == project_id, Document.status == DocumentStatus.processed)
        .limit(1)
    )
    if result.first() is None:
        raise ConflictError(
            "Upload at least one document and wait until it is processed before generating"
        )


async def load_project_document(
    session: AsyncSession,
    current_user: User,
    project_id: uuid.UUID,
    document_id: uuid.UUID,
) -> Document:
    project = await load_owned_project(session, current_user, project_id)
    document = await session.get(Document, document_id)
    if document is None or document.project_id != project.id:
        raise NotFoundError("Document not found")
    return document


async def discard_object(store: ObjectStore, key: str) -> None:
    try:
        await store.delete(DOCUMENTS_BUCKET, key)
    except ProviderError:
        log.warning("Could not remove stored object %s", key, exc_info=True)
