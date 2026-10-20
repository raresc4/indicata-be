import uuid

from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.models import User
from app.core.exceptions import ForbiddenError, NotFoundError, ProviderError
from app.indicator.models import (
    Indicator,
    IndicatorStatus,
    IndicatorVersion,
    VersionOrigin,
)
from app.indicator.schemas import (
    IndicatorDetailDto,
    IndicatorVersionCurrentDto,
    IndicatorVersionSummaryDto,
)
from app.llm.service import collapse_indicator_content
from app.project.models import Project


async def list_project_indicators(
    session: AsyncSession, current_user: User, project_id: uuid.UUID
) -> list[Indicator]:
    project = await session.get(Project, project_id)
    if project is None:
        raise NotFoundError("Project not found")
    if project.user_id != current_user.id:
        raise ForbiddenError("You do not have access to this project")

    result = await session.exec(
        select(Indicator)
        .where(Indicator.project_id == project_id)
        .order_by(Indicator.position)
    )
    return result.all()


async def _load_owned_indicator(
    session: AsyncSession, current_user: User, indicator_id: uuid.UUID
) -> Indicator:
    indicator = await session.get(Indicator, indicator_id)
    if indicator is None:
        raise NotFoundError("Indicator not found")

    project = await session.get(Project, indicator.project_id)
    if project is None or project.user_id != current_user.id:
        raise ForbiddenError("You do not have access to this project")

    return indicator


async def get_indicator_detail(
    session: AsyncSession, current_user: User, indicator_id: uuid.UUID
) -> IndicatorDetailDto:
    indicator = await _load_owned_indicator(session, current_user, indicator_id)

    result = await session.exec(
        select(IndicatorVersion)
        .where(IndicatorVersion.indicator_id == indicator_id)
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
        status=indicator.status,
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
    indicator_id: uuid.UUID,
    version_id: uuid.UUID,
) -> IndicatorVersionCurrentDto:
    await _load_owned_indicator(session, current_user, indicator_id)

    version = await session.get(IndicatorVersion, version_id)
    if version is None or version.indicator_id != indicator_id:
        raise NotFoundError("Indicator version not found")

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
    indicator_id: uuid.UUID,
    version_id: uuid.UUID,
    content: str,
) -> IndicatorDetailDto:
    indicator = await _load_owned_indicator(session, current_user, indicator_id)

    version = await session.get(IndicatorVersion, version_id)
    if version is None or version.indicator_id != indicator_id:
        raise NotFoundError("Indicator version not found")

    version.content = content
    session.add(version)

    indicator.status = IndicatorStatus.ready
    session.add(indicator)
    await session.commit()

    return await get_indicator_detail(session, current_user, indicator_id)


async def create_indicator_version(
    session: AsyncSession,
    current_user: User,
    indicator_id: uuid.UUID,
    content: str,
) -> IndicatorDetailDto:
    indicator = await _load_owned_indicator(session, current_user, indicator_id)

    version = IndicatorVersion(
        indicator_id=indicator.id,
        version_number=await _next_version_number(session, indicator.id),
        content=content,
        origin=VersionOrigin.edited,
    )
    session.add(version)

    indicator.status = IndicatorStatus.ready
    session.add(indicator)
    await session.commit()

    return await get_indicator_detail(session, current_user, indicator_id)


async def _next_version_number(
    session: AsyncSession, indicator_id: uuid.UUID
) -> int:
    result = await session.exec(
        select(IndicatorVersion.version_number)
        .where(IndicatorVersion.indicator_id == indicator_id)
        .order_by(IndicatorVersion.version_number.desc())
    )
    latest = result.first()
    return latest + 1 if latest is not None else 1


async def generate_indicator(
    session: AsyncSession, current_user: User, indicator_id: uuid.UUID
) -> IndicatorDetailDto:
    indicator = await _load_owned_indicator(session, current_user, indicator_id)

    indicator.status = IndicatorStatus.generating
    session.add(indicator)
    await session.commit()

    try:
        content = await collapse_indicator_content(indicator.code)
    except ProviderError:
        indicator.status = IndicatorStatus.failed
        session.add(indicator)
        await session.commit()
        raise

    version = IndicatorVersion(
        indicator_id=indicator.id,
        version_number=await _next_version_number(session, indicator.id),
        content=content,
        origin=VersionOrigin.generated,
    )
    session.add(version)

    indicator.status = IndicatorStatus.ready
    session.add(indicator)
    await session.commit()

    return await get_indicator_detail(session, current_user, indicator_id)
