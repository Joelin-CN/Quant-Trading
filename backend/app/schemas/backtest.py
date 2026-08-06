"""Backtest schemas."""

from datetime import date
from typing import Any

from pydantic import BaseModel


class BacktestRunRequest(BaseModel):
    params_overrides: dict[str, Any] | None = None
    cost_scenario: str | None = None


class BacktestRunResponse(BaseModel):
    run_id: int


class BacktestResult(BaseModel):
    run_id: int
    status: str
    metrics: dict[str, Any]
    equity_curve: list[dict[str, Any]]
    trades: list[dict[str, Any]]
    created_at: str


class OptimizeRequest(BaseModel):
    param_space: dict[str, list[Any]]
    budget: int = 200
    train_start: date
    train_end: date
    valid_start: date
    valid_end: date
    holdout_start: date | None = None
    holdout_end: date | None = None
    seed: int = 42
    penalty: float = 0.5
    # Calibrated to the low-frequency constraint (<= 4 trades/month); raise
    # to the EP004 values (30/50) for higher-frequency strategies.
    min_train_trades: int = 20
    min_valid_trades: int = 12
    params: dict[str, Any] | None = None
    cost_scenario: str = "conservative"
    strategy: str = "s1_dual_momentum"


class OptimizeResponse(BaseModel):
    run_id: int


class OptimizeResult(BaseModel):
    run_id: int
    status: str
    result: dict[str, Any]
    created_at: str
