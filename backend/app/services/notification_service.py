"""In-app notifications with pluggable channel placeholders."""

from __future__ import annotations

import logging

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Notification

logger = logging.getLogger(__name__)


def notify(session: Session, title: str, body: str = "", level: str = "info") -> Notification:
    row = Notification(title=title, body=body, level=level)
    session.add(row)
    session.commit()
    # Pluggable channels: wechat / dingtalk / email placeholders.
    _channel_placeholders(title, body, level)
    return row


def list_notifications(session: Session, limit: int = 50) -> list[Notification]:
    return list(
        session.execute(select(Notification).order_by(Notification.created_at.desc()).limit(limit)).scalars()
    )


def mark_read(session: Session, notification_id: int) -> Notification | None:
    row = session.get(Notification, notification_id)
    if row:
        row.read = True
        session.commit()
    return row


def _channel_placeholders(title: str, body: str, level: str) -> None:
    """Placeholder for wechat/dingtalk/email delivery (reserved, not implemented)."""
    logger.info("[notification:%s] %s - %s", level, title, body)

