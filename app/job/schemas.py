import uuid

from sqlmodel import SQLModel

from app.job.models import JobStatus


class GenerationBatchItemDto(SQLModel):
    indicator_id: uuid.UUID
    code: str
    status: JobStatus
    error: str | None


class GenerationBatchDto(SQLModel):
    batch_id: uuid.UUID
    active: bool
    total: int
    queued: int
    running: int
    succeeded: int
    failed: int
    items: list[GenerationBatchItemDto]
