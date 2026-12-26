import logging
import uuid
from datetime import UTC, datetime

from sqlalchemy import update
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.exceptions import AppException, ConflictError, NotFoundError, ProviderQuotaError
from app.document.ingestion import SessionFactory
from app.document.service import require_processed_documents
from app.indicator.models import Indicator, IndicatorStatus, IndicatorVersion, ProjectIndicator
from app.indicator.service import generate_indicator_version
from app.job.models import Job, JobStatus
from app.llm.embeddings import Embedder
from app.llm.template import build_retrieval_queries

log = logging.getLogger(__name__)

ERROR_MESSAGE_CHARS = 300
UNEXPECTED_ERROR_MESSAGE = "Unexpected error while generating the indicator"


def now() -> datetime:
    return datetime.now(UTC)


async def run_generation_batch(
    batch_id: uuid.UUID, session_factory: SessionFactory, embedder: Embedder
) -> None:
    try:
        while True:
            job_id = await next_queued_job_id(session_factory, batch_id)
            if job_id is None:
                return
            if not await run_job(job_id, session_factory, embedder):
                return
    except Exception:
        log.exception("Generation batch %s stopped unexpectedly", batch_id)


async def next_queued_job_id(
    session_factory: SessionFactory, batch_id: uuid.UUID
) -> uuid.UUID | None:
    async with session_factory() as session:
        result = await session.exec(
            select(Job.id)
            .join(ProjectIndicator, ProjectIndicator.id == Job.project_indicator_id)
            .join(Indicator, Indicator.id == ProjectIndicator.indicator_id)
            .where(Job.batch_id == batch_id, Job.status == JobStatus.queued)
            .order_by(Indicator.position, Indicator.code)
            .limit(1)
        )
        return result.first()


async def run_job(
    job_id: uuid.UUID, session_factory: SessionFactory, embedder: Embedder
) -> bool:
    async with session_factory() as session:
        job = await session.get(Job, job_id)
        if job is None or job.status != JobStatus.queued:
            return False
        batch_id = job.batch_id
        project_indicator_id = job.project_indicator_id
        job.status = JobStatus.running
        job.started_at = now()
        session.add(job)
        await session.commit()

        try:
            version = await generate_for_job(session, embedder, job)
        except ProviderQuotaError as error:
            log.warning("Generation batch %s stopped: %s", batch_id, error)
            await session.rollback()
            await release_indicator(session, project_indicator_id)
            await fail_unfinished_jobs(session, batch_id, error.message)
            return False
        except ConflictError as error:
            log.warning("Generation batch %s stopped: %s", batch_id, error)
            await session.rollback()
            await fail_unfinished_jobs(session, batch_id, error.message)
            return False
        except Exception as error:
            log.warning("Generation job %s failed: %s", job_id, error, exc_info=True)
            await session.rollback()
            message = error.message if isinstance(error, AppException) else UNEXPECTED_ERROR_MESSAGE
            await mark_job_failed(session, job_id, message)
            return True

        job.status = JobStatus.succeeded
        job.result_version_id = version.id if version else None
        job.finished_at = now()
        session.add(job)
        await session.commit()
        return True


async def generate_for_job(
    session: AsyncSession, embedder: Embedder, job: Job
) -> IndicatorVersion | None:
    project_indicator = await session.get(ProjectIndicator, job.project_indicator_id)
    if project_indicator is None:
        raise NotFoundError("Indicator not found")
    if project_indicator.status != IndicatorStatus.empty:
        return None

    indicator = await session.get(Indicator, project_indicator.indicator_id)
    if indicator is None:
        raise NotFoundError("Indicator not found")
    queries = build_retrieval_queries(indicator.code)
    await require_processed_documents(session, job.project_id)

    return await generate_indicator_version(
        session, embedder, project_indicator, indicator, queries
    )


async def mark_job_failed(session: AsyncSession, job_id: uuid.UUID, message: str) -> None:
    job = await session.get(Job, job_id, populate_existing=True)
    if job is None:
        return
    job.status = JobStatus.failed
    job.error = message[:ERROR_MESSAGE_CHARS]
    job.finished_at = now()
    session.add(job)

    if job.project_indicator_id is not None:
        project_indicator = await session.get(
            ProjectIndicator, job.project_indicator_id, populate_existing=True
        )
        if project_indicator is not None and project_indicator.status == IndicatorStatus.generating:
            project_indicator.status = IndicatorStatus.failed
            session.add(project_indicator)
    await session.commit()


async def release_indicator(
    session: AsyncSession, project_indicator_id: uuid.UUID | None
) -> None:
    if project_indicator_id is None:
        return
    project_indicator = await session.get(
        ProjectIndicator, project_indicator_id, populate_existing=True
    )
    if project_indicator is None or project_indicator.status not in (
        IndicatorStatus.generating,
        IndicatorStatus.failed,
    ):
        return
    project_indicator.status = IndicatorStatus.empty
    session.add(project_indicator)
    await session.commit()


async def fail_unfinished_jobs(
    session: AsyncSession, batch_id: uuid.UUID | None, message: str
) -> None:
    await session.exec(
        update(Job)
        .where(
            Job.batch_id == batch_id,
            Job.status.in_((JobStatus.queued, JobStatus.running)),
        )
        .values(
            status=JobStatus.failed,
            error=message[:ERROR_MESSAGE_CHARS],
            finished_at=now(),
        )
    )
    await session.commit()
