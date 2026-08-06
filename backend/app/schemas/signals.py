"""Signal schemas."""

from datetime import date, datetime

from pydantic import BaseModel

from app.schemas.trading import TradingMode


class SignalOut(BaseModel):
    id: int
    trade_date: date
    symbol: str
    symbol_name: str
    action: str
    score: float
    reason: str
    est_cost: float
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class SignalConfirm(BaseModel):
    decision: str  # confirm | reject
    mode: TradingMode = "paper"
