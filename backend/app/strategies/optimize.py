"""Strategy parameter optimization with EP004-style search discipline.

Three-segment data discipline (documented contract):
- TRAIN window: parameters are fitted here.
- VALID window: never fitted; used only to score and select parameters.
- HOLDOUT window: physically excluded from the search; its metrics are
  disclosed only after the best parameter set has been chosen ("揭盲").

Signals are computed once on the full close panel (warm-up, same convention
as walk_forward), then evaluated inside each window by the backtest engine.
"""

from __future__ import annotations

import itertools
import random
import time
from collections.abc import Callable

import numpy as np
import pandas as pd

from app.strategies.validation import dsr, run_window


def uniform_loss(
    train_sharpe: float,
    valid_sharpe: float,
    train_trades: int,
    valid_trades: int,
    penalty: float = 0.5,
    min_train_trades: int = 20,
    min_valid_trades: int = 12,
) -> float:
    """EP004-style unified objective.

    loss = -(valid_sharpe - penalty * max(0, train_sharpe - valid_sharpe))

    A segment with too few trades gets a heavy penalty while keeping a
    gradient (loss = 100 - train_sharpe) so the search space is not constant.

    Defaults are calibrated to this project's low-frequency constraint
    (<= 4 trades/month => <= 48/year, so EP004's 30/50 defaults would make
    the guard dominate every trial). Pass the EP004 values explicitly when
    optimizing higher-frequency strategies.
    """
    if int(valid_trades) < int(min_valid_trades):
        return 100.0 - float(train_sharpe)
    if int(train_trades) < int(min_train_trades):
        return 100.0 - float(train_sharpe)
    gap = max(0.0, float(train_sharpe) - float(valid_sharpe))
    return -(float(valid_sharpe) - float(penalty) * gap)


def expand_param_space(param_space: dict[str, list]) -> list[dict]:
    """Cartesian (grid) expansion of the parameter space."""
    keys = list(param_space)
    return [dict(zip(keys, combo)) for combo in itertools.product(*[param_space[k] for k in keys])]


def sample_trials(param_space: dict[str, list], budget: int, seed: int) -> list[dict]:
    """Full grid when it fits the budget, otherwise a seeded random sample."""
    all_combos = expand_param_space(param_space)
    if len(all_combos) <= budget:
        return all_combos
    rng = random.Random(seed)
    return rng.sample(all_combos, budget)


def _equity_series(result: dict) -> pd.Series | None:
    curve = result.get("equity_curve", [])
    if not curve:
        return None
    return pd.Series(
        [x["equity"] for x in curve],
        index=pd.DatetimeIndex([x["date"] for x in curve]),
    )


def _fmt(value) -> str:
    return str(value.date()) if hasattr(value, "date") else str(value)


def _int_or_none(value) -> int | None:
    # int() is required for JSON safety: pandas returns numpy scalars here.
    return None if pd.isna(value) else int(value)


def _safe_dsr(equity: pd.Series | None, trial_sharpes: list[float]) -> float:
    if equity is None or len(equity) < 3:
        return 0.0
    return float(dsr(equity, trial_sharpes=trial_sharpes))


def _percentile_rank(values: list[float], x: float) -> float:
    arr = np.asarray(values, dtype=float)
    arr = arr[np.isfinite(arr)]
    if arr.size == 0:
        return 0.0
    return float((arr <= x).mean())


def _corr(a: list[float], b: list[float]) -> float | None:
    x = np.asarray(a, dtype=float)
    y = np.asarray(b, dtype=float)
    mask = np.isfinite(x) & np.isfinite(y)
    if mask.sum() < 3 or float(np.std(x[mask])) == 0 or float(np.std(y[mask])) == 0:
        return None
    return round(float(np.corrcoef(x[mask], y[mask])[0, 1]), 3)


def run_optimize(
    panel: dict[str, pd.DataFrame],
    strategy_fn: Callable,
    param_space: dict[str, list],
    train_range: tuple,
    valid_range: tuple,
    budget: int = 200,
    seed: int = 42,
    penalty: float = 0.5,
    min_train_trades: int = 20,
    min_valid_trades: int = 12,
    params: dict | None = None,
    cost_scenario: str = "conservative",
    holdout_range: tuple | None = None,
    market: pd.Series | None = None,
) -> dict:
    """Search ``param_space`` against TRAIN/VALID windows and report best params.

    Returns best parameters plus full VALID metrics, DSR (deflated Sharpe
    using the trial valid-Sharpe variance), a plateau/spike selection
    suggestion, the holdout disclosure (if a range is given), and the full
    trial log (params / train_sharpe / valid_sharpe / loss).
    """
    closes = pd.DataFrame(
        {s: d.set_index("date")["close"] for s, d in panel.items()}
    ).sort_index()
    if market is None:
        market = closes["510300"] if "510300" in closes else closes.iloc[:, 0]
    market = market.reindex(closes.index)
    target_cache: dict[tuple, pd.DataFrame] = {}

    def targets_for(p: dict) -> pd.DataFrame:
        key = tuple(sorted((k, repr(v)) for k, v in p.items()))
        if key not in target_cache:
            target_cache[key] = strategy_fn(closes, market, p)
        return target_cache[key]

    trials: list[dict] = []
    valid_sharpes: list[float] = []
    train_sharpes: list[float] = []
    best: dict | None = None
    best_loss = float("inf")
    best_train: dict | None = None
    best_valid: dict | None = None
    best_argmax_valid: dict | None = None
    best_argmax_valid_equity: pd.Series | None = None
    best_valid_equity: pd.Series | None = None
    started = time.time()

    for combo in sample_trials(param_space, budget, seed):
        p = {**(params or {}), **combo}
        train_res = run_window(panel, targets_for(p), train_range, p, cost_scenario)
        valid_res = run_window(panel, targets_for(p), valid_range, p, cost_scenario)
        tr_m = train_res.get("metrics") or {}
        va_m = valid_res.get("metrics") or {}
        train_sharpe = float(tr_m.get("sharpe", 0.0) or 0.0)
        valid_sharpe = float(va_m.get("sharpe", 0.0) or 0.0)
        train_trades = int(tr_m.get("trade_count", 0))
        valid_trades = int(va_m.get("trade_count", 0))
        loss = uniform_loss(
            train_sharpe, valid_sharpe, train_trades, valid_trades,
            penalty, min_train_trades, min_valid_trades,
        )
        valid_sharpes.append(valid_sharpe)
        train_sharpes.append(train_sharpe)
        trials.append(
            {
                "params": combo,
                "train_sharpe": round(train_sharpe, 4),
                "valid_sharpe": round(valid_sharpe, 4),
                "loss": round(loss, 4),
                "train_trades": train_trades,
                "valid_trades": valid_trades,
            }
        )
        if loss < best_loss:
            best_loss = loss
            best = combo
            best_train = train_res
            best_valid = valid_res
            best_valid_equity = _equity_series(valid_res)
        if best_argmax_valid is None or valid_sharpe > best_argmax_valid["valid_sharpe"]:
            best_argmax_valid = {
                "params": combo,
                "valid_sharpe": valid_sharpe,
                "loss": loss,
            }
            best_argmax_valid_equity = _equity_series(valid_res)

    if best is None or best_valid is None:
        return {"status": "failed", "reason": "no trials completed", "trials": trials}

    best_params = {**(params or {}), **best}
    train_metrics = best_train.get("metrics") or {}
    valid_metrics = best_valid.get("metrics") or {}
    dsr_value = _safe_dsr(best_valid_equity, valid_sharpes)
    dsr_argmax = _safe_dsr(best_argmax_valid_equity, valid_sharpes)
    selected_valid = float(valid_metrics.get("sharpe", 0.0) or 0.0)
    valid_sharpe_percentile = _percentile_rank(valid_sharpes, selected_valid)
    train_valid_corr = _corr(train_sharpes, valid_sharpes)

    holdout_metrics = None
    if holdout_range is not None:
        holdout_res = run_window(panel, targets_for(best_params), holdout_range, best_params, cost_scenario)
        holdout_metrics = holdout_res.get("metrics") or None

    return {
        "status": "done",
        "elapsed_seconds": round(time.time() - started, 2),
        "budget": budget,
        "seed": seed,
        "penalty": penalty,
        "min_train_trades": min_train_trades,
        "min_valid_trades": min_valid_trades,
        "param_space": param_space,
        "train_range": [_fmt(x) for x in train_range],
        "valid_range": [_fmt(x) for x in valid_range],
        "holdout_range": [_fmt(x) for x in holdout_range] if holdout_range else None,
        "cost_scenario": cost_scenario,
        "best_params": best,
        "best_loss": round(best_loss, 4),
        "train_metrics": train_metrics,
        "valid_metrics": valid_metrics,
        "dsr": round(dsr_value, 4),
        "dsr_argmax": round(dsr_argmax, 4),
        "valid_sharpe_percentile": round(valid_sharpe_percentile, 3),
        "train_valid_corr": train_valid_corr,
        "selection": selection_suggestion(trials, best, param_space),
        "holdout_metrics": holdout_metrics,
        "n_trials": len(trials),
        "trials": trials,
    }


def selection_suggestion(
    trials: list[dict],
    best_by_loss: dict,
    param_space: dict[str, list],
    spike_threshold: float = 0.25,
) -> dict:
    """Compare the argmax valid-Sharpe pick against its 1-hop neighbourhood.

    A best point whose neighbourhood median is far below the point itself is a
    spike (argmax = the largest noise draw); prefer the plateau / loss-ranked
    pick instead.
    """
    if not trials or not best_by_loss:
        return {"argmax": None, "plateau": None, "spike_detected": False, "recommendation": "none"}
    argmax = max(trials, key=lambda t: t["valid_sharpe"])
    keys = list(param_space)

    def distance(a: dict, b: dict) -> int:
        return sum(a[k] != b[k] for k in keys)

    neighbours = [t for t in trials if 0 < distance(t["params"], argmax["params"]) <= 1]
    plateau = None
    spike = False
    if neighbours:
        median = float(np.median([t["valid_sharpe"] for t in neighbours]))
        plateau = {
            "params": argmax["params"],
            "valid_sharpe": round(median, 4),
            "n_neighbours": len(neighbours),
        }
        spike = argmax["valid_sharpe"] - median > spike_threshold
    best_loss = min(t["loss"] for t in trials)
    return {
        "argmax": {
            "params": argmax["params"],
            "valid_sharpe": round(argmax["valid_sharpe"], 4),
            "loss": round(argmax["loss"], 4),
        },
        "plateau": plateau,
        "spike_detected": bool(spike),
        "recommendation": "plateau" if spike else "argmax",
        "best_by_loss": {
            "params": best_by_loss,
            "loss": round(best_loss, 4),
        },
    }


def alpha_beta_decompose(
    equity: pd.Series, market: pd.Series, min_periods: int = 60
) -> dict:
    """Regress daily strategy returns on the market.

    Returns beta, R^2, annualized alpha and an estimated average net exposure
    (long-only proxy: mean return ratio on high-market-movement days).
    """
    eq = pd.Series(equity).dropna()
    mk = pd.Series(market).dropna()
    idx = eq.index.intersection(mk.index)
    if len(idx) < min_periods:
        return {}
    rs = eq.reindex(idx).pct_change().dropna()
    rm = mk.reindex(idx).pct_change().dropna()
    common = rs.index.intersection(rm.index)
    rs = rs.reindex(common).to_numpy(dtype=float)
    rm = rm.reindex(common).to_numpy(dtype=float)
    if len(rs) < min_periods:
        return {}
    var_m = float(np.var(rm, ddof=1))
    if var_m <= 0:
        return {}
    beta = float(np.cov(rs, rm, ddof=1)[0, 1] / var_m)
    alpha_daily = float(np.mean(rs) - beta * np.mean(rm))
    corr = float(np.corrcoef(rs, rm)[0, 1])
    median_abs = float(np.median(np.abs(rm)))
    mask = np.abs(rm) > median_abs
    net_exposure = None
    if mask.sum() > 0 and np.all(rm[mask] != 0.0):
        net_exposure = float(np.mean(rs[mask] / rm[mask]))
    return {
        "beta": round(beta, 3),
        "r_squared": round(corr * corr, 4),
        "alpha_annual": round(alpha_daily * 252.0, 4),
        "net_exposure": round(net_exposure, 3) if net_exposure is not None else None,
        "n_days": len(rs),
    }


def lookahead_check(
    strategy_fn: Callable,
    panel: dict[str, pd.DataFrame],
    market: pd.Series | None = None,
    params: dict | None = None,
    max_checks: int = 60,
    min_history: int = 90,
) -> dict:
    """Full-vs-truncated signal comparison (factor_causality_check style).

    For sampled dates ``t`` the strategy is recomputed on history truncated at
    ``t`` and row ``t`` is compared with the full-history run. Any mismatch
    means the strategy reads data beyond ``t`` (a future function).
    """
    closes = pd.DataFrame(
        {s: d.set_index("date")["close"] for s, d in panel.items()}
    ).sort_index()
    if market is None:
        market = closes["510300"] if "510300" in closes else closes.iloc[:, 0]
    market = market.reindex(closes.index)
    full_targets = strategy_fn(closes, market, params or {})
    dates = list(closes.index)
    if len(dates) < min_history + 2:
        return {
            "clean": False,
            "violations": [],
            "checked_dates": 0,
            "error": "insufficient history",
        }
    step = max(1, (len(dates) - min_history) // max_checks)
    check_dates = list(dates[min_history::step][:max_checks])
    if dates[-1] not in check_dates:
        check_dates.append(dates[-1])
    violations: list[dict] = []
    for t in check_dates:
        trunc = closes.loc[:t]
        trunc_market = market.reindex(trunc.index)
        trunc_targets = strategy_fn(trunc, trunc_market, params or {})
        if t not in trunc_targets.index:
            continue
        full_row = full_targets.loc[t]
        trunc_row = trunc_targets.loc[t]
        for sym in closes.columns:
            fv = full_row.get(sym)
            tv = trunc_row.get(sym)
            if pd.isna(fv) and pd.isna(tv):
                continue
            if pd.isna(fv) != pd.isna(tv) or fv != tv:
                violations.append(
                    {
                        "date": str(t.date()),
                        "symbol": sym,
                        "full_target": _int_or_none(fv),
                        "truncated_target": _int_or_none(tv),
                    }
                )
    return {
        "clean": len(violations) == 0,
        "n_violations": len(violations),
        "violations": violations[:50],
        "checked_dates": len(check_dates),
        "method": "full-vs-truncated",
    }
