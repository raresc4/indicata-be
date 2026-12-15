from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.exceptions import NotFoundError
from app.indicator.service import ensure_project_indicators
from app.project.models import Project, University
from app.project.schemas import ProjectCreateDto
from app.auth.models import User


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
