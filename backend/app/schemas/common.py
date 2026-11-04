from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

T = TypeVar("T")


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int = Field(ge=1)
    page_size: int = Field(ge=1, le=100)


class Message(BaseModel):
    message: str


class HealthResponse(BaseModel):
    status: str
    database: str
    environment: str


class ReadinessResponse(BaseModel):
    """Dependency readiness, deliberately free of versions and configuration."""

    status: str
    checks: dict[str, str]
