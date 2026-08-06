"""Parameter repository."""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Param


class ParamRepo:
    @staticmethod
    def all(session: Session) -> list[Param]:
        return list(session.execute(select(Param).order_by(Param.group, Param.key)).scalars())

    @staticmethod
    def group(session: Session, group: str) -> list[Param]:
        return list(
            session.execute(
                select(Param).where(Param.group == group).order_by(Param.key)
            ).scalars()
        )

    @staticmethod
    def get(session: Session, group: str, key: str) -> Param | None:
        return session.execute(
            select(Param).where(Param.group == group, Param.key == key)
        ).scalar_one_or_none()

    @staticmethod
    def upsert(session: Session, group: str, key: str, value, version: int) -> Param:
        row = ParamRepo.get(session, group, key)
        if row is None:
            row = Param(group=group, key=key, value=value, version=version)
            session.add(row)
        else:
            row.value = value
            row.version = version
        return row

