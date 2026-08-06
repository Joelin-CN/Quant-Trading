"""Market data routes."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.schemas.market import BarsResponse, Quote
from app.services import market_service

router = APIRouter(prefix="/market", tags=["market"])


@router.get("/bars", response_model=BarsResponse)
def bars(symbol: str, period: str = "1d", start: str | None = None, end: str | None = None, live: bool = False):
    try:
        return market_service.get_bars(symbol, period, start, end, live)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/quote", response_model=Quote)
def quote(symbol: str, db: Session = Depends(get_db)):
    return market_service.get_quote(db, symbol)
