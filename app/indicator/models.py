import uuid
from datetime import UTC, datetime
from enum import Enum

from sqlmodel import Field, SQLModel, UniqueConstraint

from app.project.models import Level


class IndicatorStatus(str, Enum):
    empty = "empty"
    generating = "generating"
    ready = "ready"
    failed = "failed"


class VersionOrigin(str, Enum):
    generated = "generated"
    edited = "edited"
    unified = "unified"


class Indicator(SQLModel, table=True):
    __tablename__ = "indicator"
    __table_args__ = (UniqueConstraint("level", "code"),)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    level: Level = Field(index=True)
    code: str
    title: str
    position: int


class ProjectIndicator(SQLModel, table=True):
    __tablename__ = "projectindicator"
    __table_args__ = (UniqueConstraint("project_id", "indicator_id"),)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    project_id: uuid.UUID = Field(foreign_key="project.id", index=True)
    indicator_id: uuid.UUID = Field(foreign_key="indicator.id", index=True)
    status: IndicatorStatus = Field(default=IndicatorStatus.empty)


class IndicatorVersion(SQLModel, table=True):
    __tablename__ = "indicatorversion"
    __table_args__ = (UniqueConstraint("project_indicator_id", "version_number"),)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    project_indicator_id: uuid.UUID = Field(foreign_key="projectindicator.id")
    version_number: int
    content: str
    origin: VersionOrigin
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class IndicatorVersionSource(SQLModel, table=True):
    __tablename__ = "indicatorversionsource"

    version_id: uuid.UUID = Field(
        foreign_key="indicatorversion.id", primary_key=True
    )
    document_id: uuid.UUID = Field(foreign_key="document.id", primary_key=True)
    excerpt: str | None = Field(default=None)
