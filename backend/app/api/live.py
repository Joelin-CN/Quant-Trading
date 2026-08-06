"""Live-trading routes (gated by LIVE_ENABLED; demo placeholder data)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.schemas.live import LiveAccountOut, LiveOrderOut, LivePositionOut, LiveStatusOut
from app.services import live_service

router = APIRouter(prefix="/live", tags=["live"])


def _guard() -> None:
    live_service.require_live_enabled()


@router.get("/status", response_model=LiveStatusOut)
def status():
    _guard()
    return {"enabled": True, "demo": True, "broker": "placeholder"}


@router.get("/account", response_model=LiveAccountOut)
def account(db: Session = Depends(get_db)):
    _guard()
    return live_service.account(db)


@router.get("/positions", response_model=list[LivePositionOut])
def positions(db: Session = Depends(get_db)):
    _guard()
    return live_service.positions(db)


@router.get("/orders", response_model=list[LiveOrderOut])
def orders(db: Session = Depends(get_db)):
    _guard()
    return live_service.orders(db)


@router.get("/performance")
def performance(db: Session = Depends(get_db)):
    _guard()
    return live_service.performance(db)
