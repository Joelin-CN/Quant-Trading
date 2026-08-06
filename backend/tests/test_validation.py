"""Tests for DSR (trial-Sharpe variance), PBO/CSCV and walk-forward warm-up."""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.strategies.validation import dsr, pbo, walk_forward


def _equity_from_returns(rets: np.ndarray, start: float = 1000.0) -> pd.Series:
    nav = start * np.cumprod(1 + rets)
    return pd.Series(nav)


def test_dsr_uses_trial_sharpe_variance():
    rng = np.random.default_rng(0)
    rets = rng.normal(0.001, 0.01, 300)
    equity = _equity_from_returns(rets)
    low_var = [0.5, 0.55, 0.6, 0.52, 0.58]
    high_var = [-2.0, -1.0, 0.0, 1.5, 3.0]
    d_low = dsr(equity, n_trials=5, trial_sharpes=low_var)
    d_high = dsr(equity, n_trials=5, trial_sharpes=high_var)
    assert d_low > d_high


def test_pbo_dominant_strategy_is_zero():
    rng = np.random.default_rng(1)
    dates = pd.bdate_range("2020-01-01", periods=400)
    cols = {}
    cols["winner"] = np.linspace(100.0, 300.0, len(dates)) + rng.normal(0, 0.5, len(dates))
    for i in range(4):
        cols[f"noise_{i}"] = 100 * np.cumprod(1 + rng.normal(0, 0.01, len(dates)))
    matrix = pd.DataFrame(cols, index=dates)
    result = pbo(matrix, S=8)
    assert result["pbo"] == 0.0
    assert result["n_splits"] == 70


def test_pbo_random_strategies_around_half():
    rng = np.random.default_rng(2)
    dates = pd.bdate_range("2020-01-01", periods=400)
    cols = {f"s{i}": 100 * np.cumprod(1 + rng.normal(0, 0.01, len(dates))) for i in range(6)}
    matrix = pd.DataFrame(cols, index=dates)
    result = pbo(matrix, S=8)
    assert 0.15 <= result["pbo"] <= 0.85


def test_walk_forward_warmup_returns_oos_equity():
    rng = np.random.default_rng(3)
    dates = pd.bdate_range("2019-01-01", periods=900)
    closes = pd.DataFrame(
        {s: 100 * np.cumprod(1 + rng.normal(0.0003, 0.012, len(dates))) for s in ["A", "B", "C"]},
        index=dates,
    )
    panel = {}
    for s in closes.columns:
        df = pd.DataFrame({
            "date": dates, "open": closes[s], "high": closes[s] * 1.01,
            "low": closes[s] * 0.99, "close": closes[s],
            "volume": 1_000_000, "amount": 5_000_000,
        })
        panel[s] = df
    market = closes["A"]

    def fn(c, m, p):
        from app.strategies.strategies import s1_dual_momentum
        return s1_dual_momentum(c, m, p)

    grid = [{"momentum_fast": 20, "trend_ma": 20, "trend_ma_long": 60}]
    params = {"top_n": 2, "buffer_rank": 3, "max_holdings": 2, "lot_size": 100}
    result = walk_forward(
        panel, fn, market, grid,
        train_years=2, test_years=1, params=params, cost_scenario="optimistic",
    )
    assert result["folds"], "expected at least one fold"
    assert result["folds"][0]["test_equity"], "expected OOS equity curve"
    assert "test" in result["folds"][0]
