"""Backtest schemas."""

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

