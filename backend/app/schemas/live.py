"""Live-trading schemas (placeholder / gated)."""

from datetime import datetime

from pydantic import BaseModel


class LiveAccountOut(BaseModel):
    initial_capital: float
    cash: float
    equity: float
    nav: float
    demo: bool = True


class LivePositionOut(BaseModel):
    symbol: str
    symbol_name: str
    qty: int
    avg_cost: float
    market_price: float
    market_value: float
    pnl: float
    pnl_pct: float
    stop_loss_price: float


class LiveOrderOut(BaseModel):
    id: int
    signal_id: int | None
    symbol: str
    side: str
    price: float
    qty: int
    fee: float
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class LiveStatusOut(BaseModel):
    enabled: bool
    demo: bool
    broker: str
