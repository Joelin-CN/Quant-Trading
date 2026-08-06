"""Risk status route (per account mode)."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.risk.engine import RiskEngine
from app.schemas.risk import RiskStatus

router = APIRouter(prefix="/risk", tags=["risk"])


@router.get("/status", response_model=RiskStatus)
def status(mode: str = "paper", db: Session = Depends(get_db)):
    if mode not in ("paper", "live"):
        raise HTTPException(status_code=422, detail="mode must be paper or live")
    if mode == "live" and not get_settings().live_enabled:
        raise HTTPException(status_code=403, detail="live trading is not enabled")
    return RiskEngine(db, mode=mode).status()
