from datetime import datetime

from pydantic import BaseModel, Field

from app.schemas.common import ORM


class AnnouncementIn(BaseModel):
    batch_id: str | None = None
    title: str = Field(min_length=1, max_length=160)
    body: str = Field(min_length=1)


class AnnouncementOut(ORM):
    id: str
    coach_id: str
    batch_id: str | None
    title: str
    body: str
    created_at: datetime


class NotificationOut(ORM):
    id: str
    type: str
    title: str
    body: str | None
    data: dict
    is_read: bool
    created_at: datetime
