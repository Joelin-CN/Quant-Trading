"""Risk status route."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.risk.engine import RiskEngine
from app.schemas.risk import RiskStatus

router = APIRouter(prefix="/risk", tags=["risk"])


@router.get("/status", response_model=RiskStatus)
def status(db: Session = Depends(get_db)):
    return RiskEngine(db).status()

