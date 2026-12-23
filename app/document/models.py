import uuid
from datetime import UTC, datetime
from enum import Enum

from pgvector.sqlalchemy import Vector
from sqlalchemy import Column, Computed, Index
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlmodel import Field, SQLModel, UniqueConstraint

EMBEDDING_DIMENSIONS = 1024
TEXT_SEARCH_CONFIG = "romanian"


class SourceType(str, Enum):
    upload = "upload"
    crawl = "crawl"
    search = "search"


class DocumentStatus(str, Enum):
    pending = "pending"
    processed = "processed"
    failed = "failed"


class Document(SQLModel, table=True):
    __tablename__ = "document"
    __table_args__ = (
        UniqueConstraint("project_id", "sha256", name="uq_document_project_sha256"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    project_id: uuid.UUID = Field(foreign_key="project.id", index=True)
    source_type: SourceType
    filename: str | None = Field(default=None)
    title: str | None = Field(default=None)
    source_url: str | None = Field(default=None)
    storage_path: str | None = Field(default=None)
    mime_type: str
    sha256: str | None = Field(default=None, max_length=64)
    extracted_text: str | None = Field(default=None)
    status: DocumentStatus
    error: str | None = Field(default=None)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class DocumentChunk(SQLModel, table=True):
    __tablename__ = "documentchunk"
    __table_args__ = (Index("ix_documentchunk_tsv", "tsv", postgresql_using="gin"),)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    document_id: uuid.UUID = Field(
        foreign_key="document.id", index=True, ondelete="CASCADE"
    )
    project_id: uuid.UUID = Field(foreign_key="project.id", index=True)
    position: int
    page: int
    section: str
    document_title: str
    content: str
    embedding: list[float] = Field(sa_column=Column(Vector(EMBEDDING_DIMENSIONS), nullable=False))
    embedding_model: str
    tsv: str | None = Field(
        default=None,
        sa_column=Column(
            TSVECTOR,
            Computed(
                f"to_tsvector('{TEXT_SEARCH_CONFIG}'::regconfig,"
                " document_title || ' ' || section || ' ' || content)",
                persisted=True,
            ),
        ),
    )
