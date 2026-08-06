"""Strategy optimization module tests (EP004-style discipline)."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from app.strategies.optimize import (
    alpha_beta_decompose,
    lookahead_check,
    run_optimize,
    selection_suggestion,
    uniform_loss,
)
from app.strategies.strategies import s1_dual_momentum


def _panel(dates: pd.DatetimeIndex, n_symbols: int = 3, seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    closes = pd.DataFrame(
        {
            f"S{i}": 100 * np.cumprod(1 + rng.normal(0.0005, 0.01, len(dates)))
            for i in range(n_symbols)
        },
        index=dates,
    )
    panel = {}
    for sym in closes.columns:
        panel[sym] = pd.DataFrame(
            {
                "date": dates,
                "open": closes[sym],
                "high": closes[sym] * 1.01,
                "low": closes[sym] * 0.99,
                "close": closes[sym],
                "volume": 1_000_000,
                "amount": 5_000_000,
            }
        )
    return panel


def test_uniform_loss_formula():
    # Overfit gap is penalised.
    assert uniform_loss(1.0, 0.8, 40, 60) == pytest.approx(-0.7)
    # No penalty when train <= valid.
    assert uniform_loss(0.6, 0.8, 40, 60) == pytest.approx(-0.8)
    # Default guards are calibrated low-frequency (valid >= 12, train >= 20).
    assert uniform_loss(1.0, 0.8, 40, 49) == pytest.approx(-0.7)
    assert uniform_loss(1.0, 0.8, 40, 11) == 99.0
    assert uniform_loss(1.0, 0.8, 19, 60) == 99.0
    # EP004's stricter guards remain available explicitly.
    assert uniform_loss(1.0, 0.8, 40, 49, min_valid_trades=50) == 99.0
    # Penalty is configurable.
    assert uniform_loss(1.0, 0.8, 40, 60, penalty=0.25) == pytest.approx(-(0.8 - 0.25 * 0.2))


def test_run_optimize_grid_smoke():
    dates = pd.bdate_range("2021-01-01", periods=400)
    panel = _panel(dates)
    closes = pd.DataFrame({s: d.set_index("date")["close"] for s, d in panel.items()})
    market = closes["S0"]
    params = {
        "trend_ma_long": 60,
        "market_trend_ma": 20,
        "top_n": 2,
        "buffer_rank": 3,
        "lot_size": 100,
        "commission_rate": 0.0,
        "min_commission": 0.0,
        "slippage": 0.0,
        "risk_enabled": False,
    }
    result = run_optimize(
        panel=panel,
        strategy_fn=s1_dual_momentum,
        param_space={"momentum_fast": [10, 20], "trend_ma": [15, 25]},
        train_range=(dates[60], dates[200]),
        valid_range=(dates[201], dates[300]),
        holdout_range=(dates[301], dates[380]),
        budget=4,
        seed=42,
        params=params,
        cost_scenario="optimistic",
        market=market,
    )
    assert result["status"] == "done"
    assert result["n_trials"] == 4
    assert result["best_params"] in [
        {"momentum_fast": f, "trend_ma": m}
        for f in (10, 20)
        for m in (15, 25)
    ]
    assert result["valid_metrics"].get("trade_count", 0) >= 0
    assert "sharpe" in result["valid_metrics"]
    assert 0.0 <= result["dsr"] <= 1.0
    assert 0.0 <= result["dsr_argmax"] <= 1.0
    assert 0.0 <= result["valid_sharpe_percentile"] <= 1.0
    assert "elapsed_seconds" in result and result["elapsed_seconds"] >= 0
    assert result["selection"]["argmax"]["params"] is not None
    assert result["holdout_metrics"] is not None  # disclosed after selection
    assert len(result["trials"]) == 4
    assert all({"params", "train_sharpe", "valid_sharpe", "loss"} <= t.keys() for t in result["trials"])


def test_selection_suggestion_detects_spike():
    trials = [
        {"params": {"a": 1, "b": 1}, "valid_sharpe": 2.0, "loss": -2.0},
        {"params": {"a": 1, "b": 2}, "valid_sharpe": 0.1, "loss": -0.1},
        {"params": {"a": 2, "b": 1}, "valid_sharpe": 0.2, "loss": -0.2},
        {"params": {"a": 2, "b": 2}, "valid_sharpe": 0.3, "loss": -0.3},
    ]
    sel = selection_suggestion(trials, {"a": 1, "b": 1}, {"a": [1, 2], "b": [1, 2]})
    assert sel["spike_detected"] is True
    assert sel["recommendation"] == "plateau"
    assert sel["plateau"]["valid_sharpe"] == 0.15  # median of 1-hop neighbours

    flat = [
        {"params": {"a": 1}, "valid_sharpe": 0.5, "loss": -0.5},
        {"params": {"a": 2}, "valid_sharpe": 0.45, "loss": -0.45},
    ]
    sel2 = selection_suggestion(flat, {"a": 1}, {"a": [1, 2]})
    assert sel2["spike_detected"] is False
    assert sel2["recommendation"] == "argmax"


def test_alpha_beta_decompose_recovers_beta():
    rng = np.random.default_rng(7)
    idx = pd.bdate_range("2022-01-01", periods=300)
    market_ret = rng.normal(0.0002, 0.008, len(idx))
    market = 100 * np.cumprod(1 + market_ret)
    idio = rng.normal(0.0, 0.003, len(idx))
    equity = 100 * np.cumprod(1 + 0.8 * market_ret + idio)
    out = alpha_beta_decompose(
        pd.Series(equity, index=idx), pd.Series(market, index=idx)
    )
    assert abs(out["beta"] - 0.8) < 0.25
    assert out["r_squared"] > 0.5
    assert "alpha_annual" in out
    assert out["net_exposure"] is not None


def _leaking_strategy(closes: pd.DataFrame, market: pd.Series, params: dict) -> pd.DataFrame:
    """Future-function strategy: buys when tomorrow's close is higher."""
    future = closes.shift(-1)
    return (future > closes).astype(int)


def test_lookahead_check_detects_future_function():
    dates = pd.bdate_range("2020-01-01", periods=400)
    panel = _panel(dates)
    closes = pd.DataFrame({s: d.set_index("date")["close"] for s, d in panel.items()})
    market = closes["S0"]

    leak = lookahead_check(_leaking_strategy, panel, market=market, params={})
    assert leak["clean"] is False
    assert leak["n_violations"] > 0
    assert leak["violations"][0]["full_target"] != leak["violations"][0]["truncated_target"]

    clean = lookahead_check(s1_dual_momentum, panel, market=market, params={})
    assert clean["clean"] is True
