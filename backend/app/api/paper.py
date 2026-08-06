"""Paper-trading routes."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.execution.paper import PaperEngine
from app.models import Order
from app.schemas.paper import (
    EquityPoint,
    PaperAccountOut,
    PaperOrderOut,
    PaperPositionOut,
    PaperResetRequest,
)
from app.services import audit_service

router = APIRouter(prefix="/paper", tags=["paper"])


def _engine(db: Session) -> PaperEngine:
    return PaperEngine(db)


@router.get("/account", response_model=PaperAccountOut)
def account(db: Session = Depends(get_db)):
    acc = _engine(db).ensure_account()
    return {"initial_capital": acc.initial_capital, "cash": acc.cash, "equity": acc.equity, "nav": acc.nav}


@router.post("/reset")
def reset(body: PaperResetRequest | None = None, db: Session = Depends(get_db)):
    initial = body.initial_capital if body else None
    if initial is not None and initial <= 0:
        raise HTTPException(status_code=422, detail="initial_capital must be positive")
    acc = _engine(db).reset(initial)
    audit_service.log(
        db,
        "paper_account_reset",
        {"initial_capital": acc.initial_capital, "cash": acc.cash, "equity": acc.equity, "mode": "paper"},
    )
    return {"status": "ok", "initial_capital": acc.initial_capital, "cash": acc.cash, "equity": acc.equity, "nav": acc.nav}


@router.get("/performance")
def performance(db: Session = Depends(get_db)):
    return _engine(db).performance()


@router.get("/positions", response_model=list[PaperPositionOut])
def positions(db: Session = Depends(get_db)):
    return _engine(db).positions()


@router.get("/orders", response_model=list[PaperOrderOut])
def orders(db: Session = Depends(get_db)):
    return list(db.execute(select(Order).order_by(Order.created_at.desc()).limit(100)).scalars())


@router.get("/equity", response_model=list[EquityPoint])
def equity(db: Session = Depends(get_db)):
    return _engine(db).equity_curve()
