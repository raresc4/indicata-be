import uuid
from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


class User(SQLModel, table=True):
    __tablename__ = "users"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    email: str = Field(index=True, unique=True, max_length=320)
    password: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class UserRequestDto(SQLModel):
    email: str
    password: str


class UserResponseDto(SQLModel):
    id: uuid.UUID
    email: str
