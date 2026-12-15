import uuid

from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.models import User
from app.core.exceptions import ForbiddenError, NotFoundError, ProviderError
from app.indicator.models import (
    Indicator,
    IndicatorStatus,
    IndicatorVersion,
    ProjectIndicator,
    VersionOrigin,
)
from app.indicator.schemas import (
    IndicatorDetailDto,
    IndicatorResponseDto,
    IndicatorVersionCurrentDto,
    IndicatorVersionSummaryDto,
)
from app.llm.service import collapse_indicator_content
from app.project.models import Project


async def ensure_project_indicators(session: AsyncSession, project: Project) -> None:
    existing = await session.exec(
        select(ProjectIndicator.indicator_id).where(
            ProjectIndicator.project_id == project.id
        )
    )
    existing_indicator_ids = set(existing.all())

    catalog = await session.exec(
        select(Indicator.id).where(Indicator.level == project.level)
    )
    for indicator_id in catalog.all():
        if indicator_id not in existing_indicator_ids:
            session.add(
                ProjectIndicator(project_id=project.id, indicator_id=indicator_id)
            )


async def _load_owned_project(
    session: AsyncSession, current_user: User, project_id: uuid.UUID
) -> Project:
    project = await session.get(Project, project_id)
    if project is None:
        raise NotFoundError("Project not found")
    if project.user_id != current_user.id:
        raise ForbiddenError("You do not have access to this project")
    return project


async def _load_project_indicator(
    session: AsyncSession,
    current_user: User,
    project_id: uuid.UUID,
    indicator_id: uuid.UUID,
) -> tuple[ProjectIndicator, Indicator]:
    project = await _load_owned_project(session, current_user, project_id)

    result = await session.exec(
        select(ProjectIndicator, Indicator)
        .join(Indicator, Indicator.id == ProjectIndicator.indicator_id)
        .where(
            ProjectIndicator.project_id == project.id,
            ProjectIndicator.indicator_id == indicator_id,
        )
    )
    row = result.first()
    if row is None:
        raise NotFoundError("Indicator not found")
    return row


async def _load_version(
    session: AsyncSession, project_indicator: ProjectIndicator, version_id: uuid.UUID
) -> IndicatorVersion:
    version = await session.get(IndicatorVersion, version_id)
    if version is None or version.project_indicator_id != project_indicator.id:
        raise NotFoundError("Indicator version not found")
    return version


async def list_project_indicators(
    session: AsyncSession, current_user: User, project_id: uuid.UUID
) -> list[IndicatorResponseDto]:
    project = await _load_owned_project(session, current_user, project_id)

    result = await session.exec(
        select(ProjectIndicator, Indicator)
        .join(Indicator, Indicator.id == ProjectIndicator.indicator_id)
        .where(ProjectIndicator.project_id == project.id)
        .order_by(Indicator.position)
    )
    return [
        IndicatorResponseDto(
            id=indicator.id,
            code=indicator.code,
            title=indicator.title,
            position=indicator.position,
            status=project_indicator.status,
        )
        for project_indicator, indicator in result.all()
    ]


async def get_indicator_detail(
    session: AsyncSession,
    current_user: User,
    project_id: uuid.UUID,
    indicator_id: uuid.UUID,
) -> IndicatorDetailDto:
    project_indicator, indicator = await _load_project_indicator(
        session, current_user, project_id, indicator_id
    )

    result = await session.exec(
        select(IndicatorVersion)
        .where(IndicatorVersion.project_indicator_id == project_indicator.id)
        .order_by(IndicatorVersion.version_number)
    )
    versions = result.all()

    current = versions[-1] if versions else None
    current_version = (
        IndicatorVersionCurrentDto(
            id=current.id,
            version_number=current.version_number,
            origin=current.origin,
            created_at=current.created_at,
            content=current.content,
        )
        if current is not None
        else None
    )

    return IndicatorDetailDto(
        id=indicator.id,
        code=indicator.code,
        title=indicator.title,
        position=indicator.position,
        status=project_indicator.status,
        current_version=current_version,
        versions=[
            IndicatorVersionSummaryDto(
                id=version.id,
                version_number=version.version_number,
                origin=version.origin,
                created_at=version.created_at,
            )
            for version in versions
        ],
    )


async def get_indicator_version(
    session: AsyncSession,
    current_user: User,
    project_id: uuid.UUID,
    indicator_id: uuid.UUID,
    version_id: uuid.UUID,
) -> IndicatorVersionCurrentDto:
    project_indicator, _ = await _load_project_indicator(
        session, current_user, project_id, indicator_id
    )
    version = await _load_version(session, project_indicator, version_id)

    return IndicatorVersionCurrentDto(
        id=version.id,
        version_number=version.version_number,
        origin=version.origin,
        created_at=version.created_at,
        content=version.content,
    )


async def save_indicator_version(
    session: AsyncSession,
    current_user: User,
    project_id: uuid.UUID,
    indicator_id: uuid.UUID,
    version_id: uuid.UUID,
    content: str,
) -> IndicatorDetailDto:
    project_indicator, _ = await _load_project_indicator(
        session, current_user, project_id, indicator_id
    )
    version = await _load_version(session, project_indicator, version_id)

    version.content = content
    session.add(version)

    project_indicator.status = IndicatorStatus.ready
    session.add(project_indicator)
    await session.commit()

    return await get_indicator_detail(session, current_user, project_id, indicator_id)


async def create_indicator_version(
    session: AsyncSession,
    current_user: User,
    project_id: uuid.UUID,
    indicator_id: uuid.UUID,
    content: str,
) -> IndicatorDetailDto:
    project_indicator, _ = await _load_project_indicator(
        session, current_user, project_id, indicator_id
    )

    version = IndicatorVersion(
        project_indicator_id=project_indicator.id,
        version_number=await _next_version_number(session, project_indicator.id),
        content=content,
        origin=VersionOrigin.edited,
    )
    session.add(version)

    project_indicator.status = IndicatorStatus.ready
    session.add(project_indicator)
    await session.commit()

    return await get_indicator_detail(session, current_user, project_id, indicator_id)


async def _next_version_number(
    session: AsyncSession, project_indicator_id: uuid.UUID
) -> int:
    result = await session.exec(
        select(IndicatorVersion.version_number)
        .where(IndicatorVersion.project_indicator_id == project_indicator_id)
        .order_by(IndicatorVersion.version_number.desc())
    )
    latest = result.first()
    return latest + 1 if latest is not None else 1


async def generate_indicator(
    session: AsyncSession,
    current_user: User,
    project_id: uuid.UUID,
    indicator_id: uuid.UUID,
) -> IndicatorDetailDto:
    project_indicator, indicator = await _load_project_indicator(
        session, current_user, project_id, indicator_id
    )

    project_indicator.status = IndicatorStatus.generating
    session.add(project_indicator)
    await session.commit()

    try:
        content = await collapse_indicator_content(indicator.code)
    except ProviderError:
        project_indicator.status = IndicatorStatus.failed
        session.add(project_indicator)
        await session.commit()
        raise

    version = IndicatorVersion(
        project_indicator_id=project_indicator.id,
        version_number=await _next_version_number(session, project_indicator.id),
        content=content,
        origin=VersionOrigin.generated,
    )
    session.add(version)

    project_indicator.status = IndicatorStatus.ready
    session.add(project_indicator)
    await session.commit()

    return await get_indicator_detail(session, current_user, project_id, indicator_id)
