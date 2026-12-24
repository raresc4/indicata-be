import uuid
from datetime import datetime
from enum import Enum

from sqlmodel import SQLModel

from app.project.models import Level


class ProjectStatus(str, Enum):
    not_started = "not_started"
    in_progress = "in_progress"
    complete = "complete"


class ProjectCreateDto(SQLModel):
    university_id: str
    faculty: str
    name: str
    level: Level
    program_name: str
    university_url: str | None = None


class ProjectResponseDto(SQLModel):
    id: uuid.UUID
    user_id: uuid.UUID
    university_id: str
    faculty: str
    name: str
    level: Level
    program_name: str
    university_url: str | None
    created_at: datetime
    updated_at: datetime


class IndicatorCountsDto(SQLModel):
    total: int
    empty: int
    generating: int
    ready: int
    failed: int


class DocumentCountsDto(SQLModel):
    total: int
    pending: int
    processed: int
    failed: int


class ProjectSummaryDto(SQLModel):
    id: uuid.UUID
    name: str
    level: Level
    faculty: str
    program_name: str
    university_id: str
    university_name: str
    university_acronym: str
    status: ProjectStatus
    indicator_counts: IndicatorCountsDto
    document_counts: DocumentCountsDto
    created_at: datetime
    last_activity_at: datetime
