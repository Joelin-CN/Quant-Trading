"""Notification schemas."""

from datetime import datetime

from pydantic import BaseModel


class NotificationOut(BaseModel):
    id: int
    level: str
    title: str
    body: str
    read: bool
    created_at: datetime

    model_config = {"from_attributes": True}

