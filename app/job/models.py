import uuid
from datetime import UTC, datetime
from enum import Enum

from sqlmodel import Field, SQLModel


class JobType(str, Enum):
    generate_indicator = "generate_indicator"
    unify_report = "unify_report"


class JobStatus(str, Enum):
    queued = "queued"
    running = "running"
    succeeded = "succeeded"
    failed = "failed"


class Job(SQLModel, table=True):
    __tablename__ = "job"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    project_id: uuid.UUID = Field(foreign_key="project.id")
    project_indicator_id: uuid.UUID | None = Field(
        default=None, foreign_key="projectindicator.id"
    )
    batch_id: uuid.UUID | None = Field(default=None, index=True)
    type: JobType
    status: JobStatus
    error: str | None = Field(default=None)
    result_version_id: uuid.UUID | None = Field(
        default=None, foreign_key="indicatorversion.id"
    )
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    started_at: datetime | None = Field(default=None)
    finished_at: datetime | None = Field(default=None)
