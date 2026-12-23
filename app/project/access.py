import uuid

from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.models import User
from app.core.exceptions import ForbiddenError, NotFoundError
from app.project.models import Project


async def load_owned_project(
    session: AsyncSession, current_user: User, project_id: uuid.UUID
) -> Project:
    project = await session.get(Project, project_id)
    if project is None:
        raise NotFoundError("Project not found")
    if project.user_id != current_user.id:
        raise ForbiddenError("You do not have access to this project")
    return project
