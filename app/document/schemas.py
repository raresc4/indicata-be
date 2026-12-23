import uuid
from datetime import datetime

from sqlmodel import SQLModel

from app.document.models import DocumentStatus, SourceType


class DocumentResponseDto(SQLModel):
    id: uuid.UUID
    project_id: uuid.UUID
    title: str | None
    filename: str | None
    source_type: SourceType
    mime_type: str
    status: DocumentStatus
    error: str | None
    chunk_count: int
    created_at: datetime
