import asyncio
import uuid
from collections import Counter
from collections.abc import AsyncIterator
from datetime import UTC, datetime

from sqlalchemy import update
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.models import User
from app.core.exceptions import ConflictError
from app.document.ingestion import SessionFactory
from app.document.service import require_processed_documents
from app.indicator.models import Indicator, IndicatorStatus, ProjectIndicator
from app.job.models import Job, JobStatus, JobType
from app.job.schemas import GenerationBatchDto, GenerationBatchItemDto
from app.project.access import load_owned_project

ACTIVE_STATUSES = (JobStatus.queued, JobStatus.running)
INTERRUPTED_MESSAGE = "Generation was interrupted by a server restart"


async def start_generation_batch(
    session: AsyncSession, current_user: User, project_id: uuid.UUID
) -> GenerationBatchDto:
    project = await load_owned_project(session, current_user, project_id)
    await require_processed_documents(session, project.id)
    await reject_active_batch(session, project.id)

    project_indicator_ids = await empty_project_indicator_ids(session, project.id)
    if not project_indicator_ids:
        raise ConflictError("There are no empty indicators to generate")

    batch_id = uuid.uuid4()
    session.add_all(
        Job(
            project_id=project.id,
            project_indicator_id=project_indicator_id,
            batch_id=batch_id,
            type=JobType.generate_indicator,
            status=JobStatus.queued,
        )
        for project_indicator_id in project_indicator_ids
    )
    await session.commit()

    return await batch_snapshot(session, batch_id)


async def get_generation_batch(
    session: AsyncSession, current_user: User, project_id: uuid.UUID
) -> GenerationBatchDto | None:
    project = await load_owned_project(session, current_user, project_id)
    return await latest_batch_snapshot(session, project.id)


async def open_generation_events(
    session: AsyncSession,
    session_factory: SessionFactory,
    current_user: User,
    project_id: uuid.UUID,
    poll_seconds: float,
) -> AsyncIterator[str]:
    project = await load_owned_project(session, current_user, project_id)
    return generation_events(session_factory, project.id, poll_seconds)


async def generation_events(
    session_factory: SessionFactory, project_id: uuid.UUID, poll_seconds: float
) -> AsyncIterator[str]:
    last: GenerationBatchDto | None = None
    while True:
        async with session_factory() as session:
            batch = await latest_batch_snapshot(session, project_id)
        if batch is None or not batch.active:
            yield format_event("done", batch)
            return
        if batch != last:
            yield format_event("progress", batch)
            last = batch
        await asyncio.sleep(poll_seconds)


def format_event(name: str, batch: GenerationBatchDto | None) -> str:
    data = batch.model_dump_json() if batch is not None else "null"
    return f"event: {name}\ndata: {data}\n\n"


async def latest_batch_snapshot(
    session: AsyncSession, project_id: uuid.UUID
) -> GenerationBatchDto | None:
    result = await session.exec(
        select(Job.batch_id)
        .where(Job.project_id == project_id, Job.batch_id.is_not(None))
        .order_by(Job.created_at.desc())
        .limit(1)
    )
    batch_id = result.first()
    if batch_id is None:
        return None
    return await batch_snapshot(session, batch_id)


async def batch_snapshot(session: AsyncSession, batch_id: uuid.UUID) -> GenerationBatchDto:
    result = await session.exec(
        select(Job, Indicator)
        .join(ProjectIndicator, ProjectIndicator.id == Job.project_indicator_id)
        .join(Indicator, Indicator.id == ProjectIndicator.indicator_id)
        .where(Job.batch_id == batch_id)
        .order_by(Indicator.position, Indicator.code)
    )
    items = [
        GenerationBatchItemDto(
            indicator_id=indicator.id, code=indicator.code, status=job.status, error=job.error
        )
        for job, indicator in result.all()
    ]
    counts = Counter(item.status for item in items)
    return GenerationBatchDto(
        batch_id=batch_id,
        active=any(counts[status] for status in ACTIVE_STATUSES),
        total=len(items),
        queued=counts[JobStatus.queued],
        running=counts[JobStatus.running],
        succeeded=counts[JobStatus.succeeded],
        failed=counts[JobStatus.failed],
        items=items,
    )


async def fail_interrupted_jobs(session_factory: SessionFactory) -> int:
    async with session_factory() as session:
        jobs = await session.exec(
            update(Job)
            .where(Job.status.in_(ACTIVE_STATUSES))
            .values(
                status=JobStatus.failed,
                error=INTERRUPTED_MESSAGE,
                finished_at=datetime.now(UTC),
            )
        )
        await session.exec(
            update(ProjectIndicator)
            .where(ProjectIndicator.status == IndicatorStatus.generating)
            .values(status=IndicatorStatus.failed)
        )
        await session.commit()
        return jobs.rowcount or 0


async def reject_active_batch(session: AsyncSession, project_id: uuid.UUID) -> None:
    result = await session.exec(
        select(Job.id)
        .where(Job.project_id == project_id, Job.status.in_(ACTIVE_STATUSES))
        .limit(1)
    )
    if result.first() is not None:
        raise ConflictError("Indicators are already being generated for this project")


async def empty_project_indicator_ids(
    session: AsyncSession, project_id: uuid.UUID
) -> list[uuid.UUID]:
    result = await session.exec(
        select(ProjectIndicator.id)
        .join(Indicator, Indicator.id == ProjectIndicator.indicator_id)
        .where(
            ProjectIndicator.project_id == project_id,
            ProjectIndicator.status == IndicatorStatus.empty,
        )
        .order_by(Indicator.position, Indicator.code)
    )
    return list(result.all())
