"""Risk status schema."""

from pydantic import BaseModel


class RiskStatus(BaseModel):
    max_position_pct: float
    stop_loss_pct: float
    circuit_breaker_pct: float
    positions: list[dict]
    circuit_breaker_triggered: bool
    notes: list[str]

