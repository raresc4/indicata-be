import asyncio
import logging
import uuid

from sqlalchemy import update
from sqlalchemy.ext.asyncio import async_sessionmaker
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import ProviderError
from app.core.storage import DOCUMENTS_BUCKET, ObjectStore
from app.document.chunking import ChunkDraft, chunk_pages
from app.document.extraction import (
    EmptyPdfError,
    PageOcr,
    PdfExtractionError,
    extract_pages,
    pages_to_markdown,
    tesseract_ocr,
)
from app.document.models import Document, DocumentChunk, DocumentStatus
from app.llm.embeddings import Embedder

log = logging.getLogger(__name__)

ERROR_MESSAGE_CHARS = 300
UNEXPECTED_ERROR_MESSAGE = "Unexpected error while processing the document"
INTERRUPTED_MESSAGE = "Processing was interrupted by a server restart"

SessionFactory = async_sessionmaker[AsyncSession]


def chunk_embedding_text(title: str, draft: ChunkDraft) -> str:
    return f"{title}\n{draft.section}\n{draft.content}"


async def ingest_document(
    document_id: uuid.UUID,
    session_factory: SessionFactory,
    store: ObjectStore,
    embedder: Embedder,
    ocr: PageOcr = tesseract_ocr,
) -> None:
    async with session_factory() as session:
        document = await session.get(Document, document_id)
        if document is None or document.status != DocumentStatus.pending:
            return
        try:
            await process_document(session, document, store, embedder, ocr)
        except (PdfExtractionError, ProviderError) as error:
            log.warning("Document %s could not be processed: %s", document_id, error)
            await mark_failed(session, document_id, str(error))
        except Exception:
            log.exception("Unexpected failure while processing document %s", document_id)
            await mark_failed(session, document_id, UNEXPECTED_ERROR_MESSAGE)


async def process_document(
    session: AsyncSession,
    document: Document,
    store: ObjectStore,
    embedder: Embedder,
    ocr: PageOcr,
) -> None:
    data = await store.get(DOCUMENTS_BUCKET, document.storage_path or "")
    pages = await asyncio.to_thread(extract_pages, data, get_settings().max_pdf_pages, ocr)
    drafts = chunk_pages(pages)
    if not drafts:
        raise EmptyPdfError("PDF contains no extractable text")

    title = document.title or document.filename or "Document"
    vectors = await embedder.embed([chunk_embedding_text(title, draft) for draft in drafts])

    session.add_all(
        DocumentChunk(
            document_id=document.id,
            project_id=document.project_id,
            position=position,
            page=draft.page,
            section=draft.section,
            document_title=title,
            content=draft.content,
            embedding=vector,
            embedding_model=embedder.model_name,
        )
        for position, (draft, vector) in enumerate(zip(drafts, vectors, strict=True))
    )
    document.extracted_text = pages_to_markdown(pages)
    document.status = DocumentStatus.processed
    document.error = None
    session.add(document)
    await session.commit()
    log.info("Document %s processed: %d chunks from %d pages", document.id, len(drafts), len(pages))


async def mark_failed(session: AsyncSession, document_id: uuid.UUID, message: str) -> None:
    await session.rollback()
    document = await session.get(Document, document_id, populate_existing=True)
    if document is None:
        return
    document.status = DocumentStatus.failed
    document.error = message[:ERROR_MESSAGE_CHARS]
    session.add(document)
    await session.commit()


async def fail_interrupted_documents(session_factory: SessionFactory) -> int:
    async with session_factory() as session:
        result = await session.exec(
            update(Document)
            .where(Document.status == DocumentStatus.pending)
            .values(status=DocumentStatus.failed, error=INTERRUPTED_MESSAGE)
        )
        await session.commit()
        return result.rowcount or 0
