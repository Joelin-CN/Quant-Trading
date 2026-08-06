"""Audit logging helper."""

from sqlalchemy.orm import Session

from app.models import AuditLog


def log(session: Session, action: str, detail: dict | None = None) -> None:
    session.add(AuditLog(user_action=action, detail=detail or {}))
    session.commit()

