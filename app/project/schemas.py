import uuid
from datetime import datetime

from sqlmodel import SQLModel

from app.project.models import Level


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
