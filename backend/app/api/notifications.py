"""Notification routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.schemas.notifications import NotificationOut
from app.services import notification_service

router = APIRouter(prefix="/notifications", tags=["notifications"])


@router.get("", response_model=list[NotificationOut])
def list_notifications(limit: int = 50, db: Session = Depends(get_db)):
    return notification_service.list_notifications(db, limit)


@router.post("/{notification_id}/read", response_model=NotificationOut)
def mark_read(notification_id: int, db: Session = Depends(get_db)):
    row = notification_service.mark_read(db, notification_id)
    if row is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="notification not found")
    return row

