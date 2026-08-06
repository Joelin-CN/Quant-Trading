"""Lightweight daily backtest engine with T+1, lot sizes, dual fee scenarios.

Guarantees:
- Signals are generated from close prices of day T only.
- Orders fill at the OPEN of day T+1 (with slippage).
- Shares bought on day T cannot be sold before day T+1's fill loop.
- Positions are sized in 100-share lots, rounded down.
- Suspended days (missing bars) are skipped; limit moves block fills.
- Risk overlay (position cap / stop-loss / circuit breaker) matches the
  paper-trading RiskEngine when risk_enabled=True (default).
"""

from __future__ import annotations

from typing import Callable

import numpy as np
import pandas as pd

from app.strategies.metrics import compute_metrics

# Approximate daily price limits per symbol (ETF category rules).
PRICE_LIMIT = {
    "510300": 0.098, "510500": 0.098, "512890": 0.098,
    "159915": 0.198, "588000": 0.198,
    "518880": None, "511010": None, "513100": None,
}


def _fee(amount: float, params: dict, cost_scenario: str) -> float:
    rate = float(params.get("commission_rate", 0.00005))
    min_fee = float(params.get("min_commission", 5.0))
    fee = amount * rate
    if cost_scenario == "conservative":
        fee = max(fee, min_fee)
    return round(fee, 2)


def run_backtest(
    panel: dict[str, pd.DataFrame],
    targets: pd.DataFrame,
    params: dict | None = None,
    cost_scenario: str = "conservative",
    initial_capital: float = 1000.0,
    progress_cb: Callable | None = None,
) -> dict:
    """Run the event-driven backtest.

    panel: {symbol: DataFrame(date, open, high, low, close, volume)}
    targets: DataFrame(index=date, columns=symbol) of 0/1 holding flags.
    """
    params = params or {}
    lot = int(params.get("lot_size", 100))
    slippage = float(params.get("slippage", 0.001))
    risk_enabled = bool(params.get("risk_enabled", True))
    max_pos_pct = float(params.get("max_position_pct", 0.60))
    stop_loss_pct = float(params.get("stop_loss_pct", 0.08))
    breaker_pct = float(params.get("circuit_breaker_pct", 0.15))

    closes = pd.DataFrame({sym: df.set_index("date")["close"] for sym, df in panel.items()})
    opens = pd.DataFrame({sym: df.set_index("date")["open"] for sym, df in panel.items()})
    closes = closes.sort_index()
    opens = opens.sort_index()
    # Suspended symbols have NaN close; value holdings at the last known close
    # instead of counting them as zero, which would create a fake drawdown.
    closes_val = closes.ffill()
    # Symbols whose history starts later have leading NaN; 0 * NaN == NaN would
    # poison the equity calculation even with zero position, so coerce to 0.
    close_val_arr = np.nan_to_num(closes_val.to_numpy(dtype=float), nan=0.0)
    targets = targets.reindex(index=closes.index).fillna(0)

    symbols = list(closes.columns)
    idx = closes.index
    close_arr = closes.to_numpy(dtype=float)
    open_arr = opens.to_numpy(dtype=float)
    target_arr = targets.to_numpy(dtype=float)
    limit_arr = np.array([PRICE_LIMIT.get(s) if PRICE_LIMIT.get(s) is not None else np.inf for s in symbols])
    cash = initial_capital
    positions = np.zeros(len(symbols), dtype=int)
    avg_cost = np.zeros(len(symbols), dtype=float)
    equity_curve: list[tuple[pd.Timestamp, float]] = []
    trades: list[dict] = []
    breaker_active = False
    n = len(idx)

    for i in range(n):
        t = idx[i]
        closes_t = close_arr[i]
        close_val_t = close_val_arr[i]
        mv = float(np.sum(positions * close_val_t))
        equity = cash + mv
        equity_curve.append((t, equity))

        if i == n - 1:
            break
        open_t1 = open_arr[i + 1]
        close_t = close_arr[i]
        target = target_arr[i]

        # --- Risk decisions based on day-T close, executed at T+1 open ---
        force_sell: set[int] = set()
        if risk_enabled:
            if not breaker_active and equity <= initial_capital * (1.0 - breaker_pct):
                breaker_active = True
            if breaker_active:
                force_sell = {j for j in range(len(symbols)) if positions[j] > 0}
            else:
                for j in range(len(symbols)):
                    if positions[j] > 0 and avg_cost[j] > 0 and close_val_t[j] <= avg_cost[j] * (1.0 - stop_loss_pct):
                        force_sell.add(j)

        # --- Execute sells at t1 open ---
        for j, sym in enumerate(symbols):
            if positions[j] > 0 and (target[j] == 0 or j in force_sell):
                op = open_t1[j]
                if np.isnan(op) or _blocked_np(close_t[j], op, limit_arr[j]):
                    continue  # cannot trade: skip (hold through)
                fill = float(op) * (1.0 - slippage)
                amount = fill * positions[j]
                fee = _fee(amount, params, cost_scenario)
                cash += amount - fee
                pnl = (fill - avg_cost[j]) * positions[j] - fee
                reason = "circuit_breaker" if breaker_active and target[j] == 1 else (
                    "stop_loss" if j in force_sell and target[j] == 1 else "signal"
                )
                trades.append(
                    {
                        "symbol": sym, "side": "sell", "date": str(idx[i + 1].date()),
                        "price": round(fill, 4), "qty": int(positions[j]),
                        "fee": fee, "value": amount, "pnl": round(pnl, 2), "reason": reason,
                    }
                )
                positions[j] = 0
                avg_cost[j] = 0.0

        # --- Execute buys at t1 open ---
        if risk_enabled and breaker_active:
            if progress_cb:
                progress_cb(i, n)
            continue
        for j, sym in enumerate(symbols):
            if positions[j] == 0 and target[j] == 1:
                op = open_t1[j]
                if np.isnan(op) or _blocked_np(close_t[j], op, limit_arr[j]):
                    continue
                fill = float(op) * (1.0 + slippage)
                qty = int(cash / fill // lot) * lot
                if risk_enabled and max_pos_pct > 0:
                    cap_qty = int(equity * max_pos_pct / fill // lot) * lot
                    qty = min(qty, cap_qty)
                if qty <= 0:
                    continue
                amount = fill * qty
                fee = _fee(amount, params, cost_scenario)
                if amount + fee > cash:
                    qty = int((cash - fee) / fill // lot) * lot
                    if qty <= 0:
                        continue
                    amount = fill * qty
                    fee = _fee(amount, params, cost_scenario)
                cash -= amount + fee
                positions[j] = qty
                avg_cost[j] = (fill * qty + fee) / qty
                trades.append(
                    {
                        "symbol": sym, "side": "buy", "date": str(idx[i + 1].date()),
                        "price": round(fill, 4), "qty": qty,
                        "fee": fee, "value": amount, "pnl": 0.0,
                    }
                )
        if progress_cb:
            progress_cb(i, n)

    equity_series = pd.Series(
        [e for _, e in equity_curve], index=pd.DatetimeIndex([d for d, _ in equity_curve])
    )
    years = max((idx[-1] - idx[0]).days / 365.25, 1e-9)
    metrics = compute_metrics(equity_series, trades, years)
    return {
        "schema_version": 2,
        "metrics": metrics,
        "equity_curve": [
            {"date": str(d.date()), "equity": round(e, 2)} for d, e in equity_curve
        ],
        "trades": trades,
        "years": round(years, 2),
        "initial_capital": initial_capital,
        "cost_scenario": cost_scenario,
        "risk_overlay": {
            "enabled": risk_enabled,
            "max_position_pct": max_pos_pct,
            "stop_loss_pct": stop_loss_pct,
            "circuit_breaker_pct": breaker_pct,
            "breaker_tripped": breaker_active,
        },
    }
def _blocked_np(close_t: float, open_t1: float, limit: float) -> bool:
    """Block fill when the open gaps at/beyond the daily limit."""
    if np.isnan(close_t) or close_t <= 0 or np.isnan(open_t1):
        return True
    if np.isinf(limit):
        return False
    return abs(open_t1 / close_t - 1.0) >= limit
