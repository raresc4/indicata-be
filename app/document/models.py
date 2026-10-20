import uuid
from datetime import UTC, datetime
from enum import Enum

from sqlmodel import Field, SQLModel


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

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    project_id: uuid.UUID = Field(foreign_key="project.id", index=True)
    source_type: SourceType
    filename: str | None = Field(default=None)
    source_url: str | None = Field(default=None)
    storage_path: str | None = Field(default=None)
    mime_type: str
    extracted_text: str
    status: DocumentStatus
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
