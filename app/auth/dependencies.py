from typing import Annotated

from fastapi import Depends
from sqlmodel import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.auth.models import User
from app.core.db import get_session
from app.core.exceptions import NotFoundError


async def get_current_user(
    session: Annotated[AsyncSession, Depends(get_session)],
) -> User:
    result = await session.exec(select(User).limit(1))
    user = result.first()
    if user is None:
        raise NotFoundError("No user found")
    return user


CurrentUserDep = Annotated[User, Depends(get_current_user)]
