import uuid
from collections import Counter
from datetime import datetime
from enum import Enum

from sqlalchemy import delete, func
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.models import User
from app.core.exceptions import NotFoundError
from app.core.storage import ObjectStore
from app.document.models import Document, DocumentChunk, DocumentStatus
from app.document.service import discard_object
from app.indicator.models import (
    IndicatorStatus,
    IndicatorVersion,
    IndicatorVersionSource,
    ProjectIndicator,
)
from app.indicator.service import ensure_project_indicators
from app.job.models import Job
from app.project.access import load_owned_project
from app.project.models import Project, University
from app.project.schemas import (
    DocumentCountsDto,
    IndicatorCountsDto,
    ProjectCreateDto,
    ProjectStatus,
    ProjectSummaryDto,
)

ProjectRow = tuple[Project, University]
StatusCounts = dict[uuid.UUID, Counter[Enum]]


async def create_project(session: AsyncSession, current_user: User, data: ProjectCreateDto) -> Project:
    university = await session.get(University, data.university_id)
    if university is None:
        raise NotFoundError("University not found")

    project = Project(
        user_id=current_user.id,
        university_id=data.university_id,
        faculty=data.faculty,
        name=data.name,
        level=data.level,
        program_name=data.program_name,
        university_url=data.university_url,
    )
    session.add(project)
    await ensure_project_indicators(session, project)
    await session.commit()
    await session.refresh(project)
    return project


async def list_projects(session: AsyncSession, current_user: User) -> list[ProjectSummaryDto]:
    result = await session.exec(
        select(Project, University)
        .join(University, University.id == Project.university_id)
        .where(Project.user_id == current_user.id)
    )
    summaries = await build_summaries(session, list(result.all()))
    return sorted(summaries, key=lambda summary: summary.last_activity_at, reverse=True)


async def get_project_summary(
    session: AsyncSession, current_user: User, project_id: uuid.UUID
) -> ProjectSummaryDto:
    project = await load_owned_project(session, current_user, project_id)
    university = await session.get(University, project.university_id)
    if university is None:
        raise NotFoundError("University not found")
    summaries = await build_summaries(session, [(project, university)])
    return summaries[0]


async def delete_project(
    session: AsyncSession, store: ObjectStore, current_user: User, project_id: uuid.UUID
) -> None:
    project = await load_owned_project(session, current_user, project_id)
    stored = await session.exec(
        select(Document.storage_path).where(
            Document.project_id == project.id, Document.storage_path.is_not(None)
        )
    )
    storage_paths = [path for path in stored.all() if path]

    project_indicator_ids = select(ProjectIndicator.id).where(
        ProjectIndicator.project_id == project.id
    )
    version_ids = select(IndicatorVersion.id).where(
        IndicatorVersion.project_indicator_id.in_(project_indicator_ids)
    )
    await session.exec(
        delete(IndicatorVersionSource).where(IndicatorVersionSource.version_id.in_(version_ids))
    )
    await session.exec(delete(Job).where(Job.project_id == project.id))
    await session.exec(
        delete(IndicatorVersion).where(
            IndicatorVersion.project_indicator_id.in_(project_indicator_ids)
        )
    )
    await session.exec(delete(ProjectIndicator).where(ProjectIndicator.project_id == project.id))
    await session.exec(delete(DocumentChunk).where(DocumentChunk.project_id == project.id))
    await session.exec(delete(Document).where(Document.project_id == project.id))
    await session.exec(delete(Project).where(Project.id == project.id))
    await session.commit()

    for path in storage_paths:
        await discard_object(store, path)


async def build_summaries(
    session: AsyncSession, rows: list[ProjectRow]
) -> list[ProjectSummaryDto]:
    if not rows:
        return []
    project_ids = [project.id for project, _ in rows]
    indicator_counts = await count_indicators(session, project_ids)
    document_counts = await count_documents(session, project_ids)
    last_activity = await latest_activity(session, project_ids)
    return [
        summarize(
            project,
            university,
            indicator_counts.get(project.id, Counter()),
            document_counts.get(project.id, Counter()),
            last_activity.get(project.id),
        )
        for project, university in rows
    ]


async def count_indicators(session: AsyncSession, project_ids: list[uuid.UUID]) -> StatusCounts:
    result = await session.exec(
        select(ProjectIndicator.project_id, ProjectIndicator.status, func.count())
        .where(ProjectIndicator.project_id.in_(project_ids))
        .group_by(ProjectIndicator.project_id, ProjectIndicator.status)
    )
    return group_counts(result.all())


async def count_documents(session: AsyncSession, project_ids: list[uuid.UUID]) -> StatusCounts:
    result = await session.exec(
        select(Document.project_id, Document.status, func.count())
        .where(Document.project_id.in_(project_ids))
        .group_by(Document.project_id, Document.status)
    )
    return group_counts(result.all())


def group_counts(rows: list[tuple[uuid.UUID, Enum, int]]) -> StatusCounts:
    grouped: StatusCounts = {}
    for project_id, status, count in rows:
        grouped.setdefault(project_id, Counter())[status] += count
    return grouped


async def latest_activity(
    session: AsyncSession, project_ids: list[uuid.UUID]
) -> dict[uuid.UUID, datetime]:
    versions = await session.exec(
        select(ProjectIndicator.project_id, func.max(IndicatorVersion.created_at))
        .join(IndicatorVersion, IndicatorVersion.project_indicator_id == ProjectIndicator.id)
        .where(ProjectIndicator.project_id.in_(project_ids))
        .group_by(ProjectIndicator.project_id)
    )
    documents = await session.exec(
        select(Document.project_id, func.max(Document.created_at))
        .where(Document.project_id.in_(project_ids))
        .group_by(Document.project_id)
    )
    latest: dict[uuid.UUID, datetime] = {}
    for project_id, moment in [*versions.all(), *documents.all()]:
        if project_id not in latest or moment > latest[project_id]:
            latest[project_id] = moment
    return latest


def summarize(
    project: Project,
    university: University,
    indicator_counts: Counter[Enum],
    document_counts: Counter[Enum],
    latest: datetime | None,
) -> ProjectSummaryDto:
    indicators = IndicatorCountsDto(
        total=sum(indicator_counts.values()),
        empty=indicator_counts[IndicatorStatus.empty],
        generating=indicator_counts[IndicatorStatus.generating],
        ready=indicator_counts[IndicatorStatus.ready],
        failed=indicator_counts[IndicatorStatus.failed],
    )
    documents = DocumentCountsDto(
        total=sum(document_counts.values()),
        pending=document_counts[DocumentStatus.pending],
        processed=document_counts[DocumentStatus.processed],
        failed=document_counts[DocumentStatus.failed],
    )
    return ProjectSummaryDto(
        id=project.id,
        name=project.name,
        level=project.level,
        faculty=project.faculty,
        program_name=project.program_name,
        university_id=university.id,
        university_name=university.name,
        university_acronym=university.acronym,
        status=derive_status(indicators),
        indicator_counts=indicators,
        document_counts=documents,
        created_at=project.created_at,
        last_activity_at=max(project.created_at, latest or project.created_at),
    )


def derive_status(counts: IndicatorCountsDto) -> ProjectStatus:
    if counts.ready == 0:
        return ProjectStatus.not_started
    if counts.ready == counts.total:
        return ProjectStatus.complete
    return ProjectStatus.in_progress
