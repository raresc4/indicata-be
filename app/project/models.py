import uuid
from datetime import UTC, datetime
from enum import Enum

from sqlmodel import Field, SQLModel


class Level(str, Enum):
    bachelor = "bachelor"
    master = "master"
    doctorate = "doctorate"


class University(SQLModel, table=True):
    __tablename__ = "university"

    id: str = Field(primary_key=True)
    name: str
    city: str
    county: str
    acronym: str
    url: str


class Project(SQLModel, table=True):
    __tablename__ = "project"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    user_id: uuid.UUID = Field(foreign_key="users.id", index=True)
    university_id: str = Field(foreign_key="university.id", index=True)
    faculty: str
    name: str
    level: Level
    program_name: str
    university_url: str | None = Field(default=None)
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
