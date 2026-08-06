"""Performance metrics for backtest equity curves."""

from __future__ import annotations

import math

import pandas as pd


def compute_metrics(equity: pd.Series, trades: list[dict], years: float) -> dict:
    """Compute standard performance metrics from a daily equity series."""
    equity = equity.dropna()
    if len(equity) < 2:
        return {}
    rets = equity.pct_change().dropna()
    total_return = equity.iloc[-1] / equity.iloc[0] - 1.0
    ann_return = (equity.iloc[-1] / equity.iloc[0]) ** (1.0 / max(years, 1e-9)) - 1.0
    ann_vol = float(rets.std(ddof=1) * math.sqrt(252)) if len(rets) > 1 else 0.0
    sharpe = float(rets.mean() / rets.std(ddof=1) * math.sqrt(252)) if len(rets) > 1 and rets.std(ddof=1) > 0 else 0.0
    drawdown = equity / equity.cummax() - 1.0
    max_dd = float(drawdown.min())
    # Win rate is sell-side: buys record pnl=0, so only completed round trips
    # (sell orders) contribute a realised profit/loss signal.
    wins = [t for t in trades if t.get("pnl", 0) > 0]
    win_rate = len(wins) / len(trades) if trades else 0.0
    buy_value = sum(t.get("value", 0.0) for t in trades if t.get("side") == "buy")
    sell_value = sum(t.get("value", 0.0) for t in trades if t.get("side") == "sell")
    avg_equity = float(equity.mean())
    # One-way turnover follows the fund convention: the smaller of buy/sell
    # value relative to average equity, per year. A full round trip of the
    # portfolio therefore counts as 1.0, not 2.0.
    turnover = min(buy_value, sell_value) / avg_equity / max(years, 1e-9) if avg_equity > 0 else 0.0
    months = max(len(equity) / 21.0, 1.0)
    monthly_trades = len(trades) / months if trades else 0.0
    return {
        "total_return": round(total_return, 4),
        "annual_return": round(ann_return, 4),
        "annual_vol": round(ann_vol, 4),
        "sharpe": round(sharpe, 3),
        "max_drawdown": round(max_dd, 4),
        "win_rate": round(win_rate, 4),
        "trade_count": len(trades),
        "monthly_trades": round(monthly_trades, 2),
        "annual_turnover": round(turnover, 2),
        "final_equity": round(float(equity.iloc[-1]), 2),
    }
