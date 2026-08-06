"""Backtest engine rule tests: no-lookahead, T+1, lots, dual fees."""

from __future__ import annotations

import numpy as np
import pandas as pd

from app.strategies.backtest import run_backtest
from app.strategies.metrics import compute_metrics
from app.strategies.strategies import _rank_top, s1_dual_momentum


def _panel(df: pd.DataFrame) -> dict:
    return {"A": df.copy()}


def _daily(dates, opens, closes) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "date": pd.to_datetime(dates),
            "open": opens,
            "high": [max(o, c) for o, c in zip(opens, closes)],
            "low": [min(o, c) for o, c in zip(opens, closes)],
            "close": closes,
            "volume": 1_000_000,
            "amount": 5_000_000,
        }
    )


def test_no_lookahead_buy_uses_next_open():
    """Signal on day T must not buy at T close; fill must be T+1 open."""
    dates = pd.bdate_range("2026-01-01", periods=6)
    closes = [10.0, 10.2, 10.5, 10.8, 30.0, 31.0]  # huge jump before day 5
    opens = [9.9, 10.1, 10.4, 10.7, 10.9, 31.0]
    panel = _panel(_daily(dates, opens, closes))
    # Target=1 from day 3 onward (signal after day-3 close).
    targets = pd.DataFrame(
        {"A": [0, 0, 0, 1, 1, 1]}, index=pd.to_datetime(dates)
    )
    params = {"commission_rate": 0.0, "min_commission": 0.0, "slippage": 0.0, "lot_size": 100}
    res = run_backtest(panel, targets, params, "optimistic", initial_capital=10000)
    buys = [t for t in res["trades"] if t["side"] == "buy"]
    assert buys, "expected a buy"
    assert buys[0]["date"] == str(dates[4].date()), f"fill must be at day-5 open, got {buys[0]['date']}"
    assert buys[0]["price"] == 10.9


def test_t_plus_1_blocks_same_day_sell():
    """Shares bought at day-T open cannot be sold until at least day-T+1 open."""
    dates = pd.bdate_range("2026-01-01", periods=5)
    opens = [10.0, 10.2, 10.5, 10.0, 10.1]
    closes = [10.1, 10.4, 10.2, 10.1, 10.3]
    panel = _panel(_daily(dates, opens, closes))
    targets = pd.DataFrame(
        {"A": [0, 1, 0, 0, 0]}, index=pd.to_datetime(dates)
    )
    params = {"commission_rate": 0.0, "min_commission": 0.0, "slippage": 0.0, "lot_size": 100}
    res = run_backtest(panel, targets, params, "optimistic", initial_capital=10000)
    sells = [t for t in res["trades"] if t["side"] == "sell"]
    assert sells, "expected a sell"
    assert sells[0]["date"] == str(dates[3].date()), "sell must be no earlier than next open after buy"


def test_lot_rounding_and_conservative_fee():
    dates = pd.bdate_range("2026-01-01", periods=4)
    opens = [5.0, 5.1, 5.2, 5.3]
    closes = [5.05, 5.15, 5.25, 5.35]
    panel = _panel(_daily(dates, opens, closes))
    targets = pd.DataFrame({"A": [0, 1, 1, 1]}, index=pd.to_datetime(dates))
    params = {"commission_rate": 0.00005, "min_commission": 5.0, "slippage": 0.0, "lot_size": 100}
    res = run_backtest(panel, targets, params, "conservative", initial_capital=1000)
    buys = [t for t in res["trades"] if t["side"] == "buy"]
    assert buys
    assert buys[0]["qty"] % 100 == 0, "qty must be a multiple of 100"
    assert buys[0]["fee"] >= 5.0, "conservative fee must respect 5 yuan minimum"
    # optimistic scenario: fee = amount * rate, no minimum
    res2 = run_backtest(panel, targets, params, "optimistic", initial_capital=1000)
    buys2 = [t for t in res2["trades"] if t["side"] == "buy"]
    assert buys2[0]["fee"] < 5.0


def test_strategy_s1_smoke():
    dates = pd.bdate_range("2025-01-01", periods=400)
    rng = np.random.default_rng(0)
    closes = pd.DataFrame(
        {s: 100 * np.cumprod(1 + rng.normal(0.0005, 0.01, len(dates))) for s in ["A", "B", "C"]},
        index=pd.to_datetime(dates),
    )
    market = closes["A"]
    params = {"momentum_fast": 20, "trend_ma": 20, "trend_ma_long": 60, "market_trend_ma": 20}
    targets = s1_dual_momentum(closes, market, params)
    assert targets.shape == closes.shape
    assert targets.isin([0, 1]).all().all()
    assert targets.sum(axis=1).max() <= 2


def test_rank_top_buffer_reorders_by_score():
    scores = pd.Series({"A": 0.9, "B": 0.7, "C": 0.5, "D": 0.4})
    top = _rank_top(list(scores.index), scores, top_n=2, buffer_rank=3, prev_holdings=["C", "D"])
    # Old keep-first logic returned ["C", "A"]; the correct top-2 are A and B.
    assert top == ["A", "B"]


def test_position_cap_limits_buy_size():
    dates = pd.bdate_range("2026-01-01", periods=4)
    panel = _panel(_daily(dates, [10.0] * 4, [10.0] * 4))
    targets = pd.DataFrame({"A": [0, 1, 1, 1]}, index=pd.to_datetime(dates))
    params = {"commission_rate": 0.0, "min_commission": 0.0, "slippage": 0.0,
              "lot_size": 100, "risk_enabled": True, "max_position_pct": 0.5}
    res = run_backtest(panel, targets, params, "optimistic", initial_capital=10000)
    buys = [t for t in res["trades"] if t["side"] == "buy"]
    assert buys
    assert buys[0]["qty"] == 500
    assert buys[0]["value"] <= 10000 * 0.5


def test_stop_loss_sells_at_next_open():
    dates = pd.bdate_range("2026-01-01", periods=5)
    panel = _panel(_daily(dates, [10.0] * 5, [10.0, 10.0, 9.0, 9.0, 9.0]))
    targets = pd.DataFrame({"A": [0, 1, 1, 1, 1]}, index=pd.to_datetime(dates))
    params = {"commission_rate": 0.0, "min_commission": 0.0, "slippage": 0.0,
              "lot_size": 100, "risk_enabled": True, "stop_loss_pct": 0.08,
              "max_position_pct": 1.0}
    res = run_backtest(panel, targets, params, "optimistic", initial_capital=10000)
    sells = [t for t in res["trades"] if t["side"] == "sell"]
    assert sells
    assert sells[0]["date"] == str(dates[3].date())
    assert sells[0]["reason"] == "stop_loss"


def test_circuit_breaker_halts_trading():
    dates = pd.bdate_range("2026-01-01", periods=6)
    panel = _panel(_daily(dates, [10.0] * 6, [10.0, 10.0, 7.0, 7.0, 7.0, 7.0]))
    targets = pd.DataFrame({"A": [0, 1, 1, 1, 1, 1]}, index=pd.to_datetime(dates))
    params = {"commission_rate": 0.0, "min_commission": 0.0, "slippage": 0.0,
              "lot_size": 100, "risk_enabled": True, "circuit_breaker_pct": 0.15,
              "max_position_pct": 1.0}
    res = run_backtest(panel, targets, params, "optimistic", initial_capital=10000)
    sells = [t for t in res["trades"] if t["side"] == "sell"]
    buys = [t for t in res["trades"] if t["side"] == "buy"]
    assert any(t["reason"] == "circuit_breaker" for t in sells)
    assert len(buys) == 1
    assert res["risk_overlay"]["breaker_tripped"] is True


def test_suspended_holding_uses_last_close_for_valuation():
    dates = pd.bdate_range("2026-01-01", periods=5)
    a = pd.DataFrame({
        "date": pd.to_datetime(dates), "open": 10.0, "high": 10.0, "low": 10.0,
        "close": 10.0, "volume": 1_000_000, "amount": 5_000_000,
    })
    b = a.copy()
    b["close"] = [10.0, 10.0, float("nan"), 10.0, 10.0]
    panel = {"A": a, "B": b}
    targets = pd.DataFrame(
        {"A": [0, 1, 1, 1, 1], "B": [0, 1, 1, 1, 1]}, index=pd.to_datetime(dates)
    )
    params = {"commission_rate": 0.0, "min_commission": 0.0, "slippage": 0.0,
              "lot_size": 100, "risk_enabled": False}
    res = run_backtest(panel, targets, params, "optimistic", initial_capital=10000)
    eq = pd.Series([x["equity"] for x in res["equity_curve"]],
                   index=pd.DatetimeIndex([x["date"] for x in res["equity_curve"]]))
    assert eq.iloc[2] == 10000.0


def test_turnover_metric_is_one_way():
    equity = pd.Series([1000.0, 1100.0, 1210.0])
    trades = [
        {"side": "buy", "value": 500.0, "pnl": 0.0},
        {"side": "sell", "value": 500.0, "pnl": 100.0},
    ]
    metrics = compute_metrics(equity, trades, years=1.0)
    assert round(metrics["annual_turnover"], 2) == 0.45
