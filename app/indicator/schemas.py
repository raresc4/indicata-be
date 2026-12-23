import uuid
from datetime import datetime

from sqlmodel import SQLModel

from app.document.models import SourceType
from app.indicator.models import IndicatorStatus, VersionOrigin


class IndicatorResponseDto(SQLModel):
    id: uuid.UUID
    code: str
    title: str
    position: int
    status: IndicatorStatus


class IndicatorVersionSummaryDto(SQLModel):
    id: uuid.UUID
    version_number: int
    origin: VersionOrigin
    created_at: datetime


class IndicatorSourceDto(SQLModel):
    document_id: uuid.UUID
    title: str
    source_type: SourceType
    source_url: str | None
    excerpt: str | None


class IndicatorVersionCurrentDto(SQLModel):
    id: uuid.UUID
    version_number: int
    origin: VersionOrigin
    created_at: datetime
    content: str
    sources: list[IndicatorSourceDto]


class IndicatorVersionUpdateDto(SQLModel):
    content: str


class IndicatorDetailDto(SQLModel):
    id: uuid.UUID
    code: str
    title: str
    position: int
    status: IndicatorStatus
    current_version: IndicatorVersionCurrentDto | None
    versions: list[IndicatorVersionSummaryDto]
