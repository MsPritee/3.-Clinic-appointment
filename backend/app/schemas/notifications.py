import uuid
from datetime import datetime

from pydantic import BaseModel

from app.schemas.common import ORMModel


class NotificationOut(ORMModel):
    id: uuid.UUID
    type: str
    title: str
    body: str
    link: str | None = None
    read_at: datetime | None = None
    delivery_status: str = "delivered"
    created_at: datetime
    delivered_at: datetime | None = None


class NotificationPage(BaseModel):
    items: list[NotificationOut]
    total: int
    unread: int
    page: int
    page_size: int


class UnreadCount(BaseModel):
    unread: int
