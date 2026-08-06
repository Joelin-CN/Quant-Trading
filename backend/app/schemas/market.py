"""Market data schemas."""

from datetime import datetime

from pydantic import BaseModel


class Bar(BaseModel):
    datetime: str
    open: float
    high: float
    low: float
    close: float
    volume: float


class BarsResponse(BaseModel):
    symbol: str
    period: str
    bars: list[Bar]


class Quote(BaseModel):
    symbol: str
    name: str
    price: float
    change_pct: float
    volume: float
    updated_at: str

