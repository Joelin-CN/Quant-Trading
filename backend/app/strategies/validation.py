"""Walk-forward, parameter-grid, DSR/PSR, PBO/CSCV and Monte-Carlo diagnostics."""

from __future__ import annotations

import itertools
import math
import random
from datetime import timedelta

import numpy as np
import pandas as pd
from scipy.stats import norm

from app.strategies.backtest import run_backtest


def _sharpe_from_equity(equity: pd.Series) -> float:
    rets = equity.pct_change().dropna()
    if len(rets) < 2 or rets.std(ddof=1) == 0:
        return 0.0
    return float(rets.mean() / rets.std(ddof=1) * math.sqrt(252))


def _moments(rets: pd.Series) -> tuple[float, float, float]:
    n = len(rets)
    if n < 3:
        return 0.0, 0.0, 3.0
    std = rets.std(ddof=1)
    if std == 0:
        return 0.0, 0.0, 3.0
    centered = (rets - rets.mean()) / std
    skew = float((centered**3).mean())
    kurt = float((centered**4).mean())
    return skew, kurt, n


def psr(equity: pd.Series, benchmark_annual: float = 0.0) -> float:
    """Probabilistic Sharpe ratio (Bailey & Lopez de Prado)."""
    rets = equity.pct_change().dropna()
    if len(rets) < 3:
        return 0.0
    sd = rets.std(ddof=1)
    if sd == 0 or not np.isfinite(sd):
        return 0.0  # flat equity curve has no meaningful Sharpe
    sharpe = float(rets.mean() / rets.std(ddof=1))
    skew, kurt, n = _moments(rets)
    benchmark = benchmark_annual / math.sqrt(252)
    numerator = (sharpe - benchmark) * math.sqrt(n - 1)
    denominator = math.sqrt(1 - skew * sharpe + (kurt - 1) / 4 * sharpe**2)
    if denominator <= 0:
        return 0.0
    return float(norm.cdf(numerator / denominator))


def dsr(equity: pd.Series, n_trials: int = 100, trial_sharpes=None) -> float:
    """Deflated Sharpe ratio with multiple-testing correction.

    When ``trial_sharpes`` is provided, the expected maximum Sharpe under the
    null uses the empirical variance of the trial Sharpes (Bailey & Lopez de
    Prado 2014). Otherwise a count-only approximation is used for backwards
    compatibility.
    """
    rets = equity.pct_change().dropna()
    if len(rets) < 3:
        return 0.0
    sd = rets.std(ddof=1)
    if sd == 0 or not np.isfinite(sd):
        return 0.0  # flat equity curve has no meaningful Sharpe
    sharpe = float(rets.mean() / rets.std(ddof=1))
    skew, kurt, n = _moments(rets)
    gamma_euler = 0.5772156649
    if trial_sharpes is not None:
        arr = np.asarray(trial_sharpes, dtype=float)
        arr = arr[np.isfinite(arr)]
        n_trials = max(len(arr), 2)
        var_sr = float(np.var(arr, ddof=1))
        if var_sr > 0:
            z1 = norm.ppf(1.0 - 1.0 / n_trials)
            z2 = norm.ppf(1.0 - 1.0 / (n_trials * math.e))
            max_sharpe_expected = math.sqrt(var_sr) * (
                (1 - gamma_euler) * z1 + gamma_euler * z2
            )
        else:
            max_sharpe_expected = 0.0
    else:
        n_trials = max(int(n_trials), 2)
        z1 = norm.ppf(1.0 - 1.0 / n_trials)
        z2 = norm.ppf(1.0 - 1.0 / (n_trials * math.e))
        max_sharpe_expected = ((1 - gamma_euler) * z1 + gamma_euler * z2) / math.sqrt(n)
    numerator = (sharpe - max_sharpe_expected) * math.sqrt(n - 1)
    denominator = math.sqrt(1 - skew * sharpe + (kurt - 1) / 4 * sharpe**2)
    if denominator <= 0:
        return 0.0
    return float(norm.cdf(numerator / denominator))


def _nan_sharpe(rets: pd.DataFrame) -> np.ndarray:
    """Per-column Sharpe on a returns frame, ignoring NaN bars."""
    out = np.zeros(rets.shape[1], dtype=float)
    for i, col in enumerate(rets.columns):
        r = rets[col].to_numpy(dtype=float)
        r = r[np.isfinite(r)]
        if r.size < 2:
            continue
        sd = float(np.std(r, ddof=1))
        if sd > 0:
            out[i] = float(np.mean(r)) / sd
    return out


def pbo(equity_matrix: pd.DataFrame, S: int = 8) -> dict:
    """Probability of Backtest Overfitting via Combinatorial-Symmetric CV.

    Bailey, Borwein, Lopez de Prado & Zhu (2014). Columns are parameter
    trials, rows are aligned dates. The time axis is split into ``S``
    contiguous blocks; every S/2-sized subset is used as in-sample and the
    complement as out-of-sample. The in-sample best trial's OOS rank (1 =
    worst, N = best) is transformed to ``lambda = ln(r / (N + 1 - r))`` and
    PBO is the fraction of splits with ``lambda <= 0``.
    """
    if S % 2 != 0 or S < 4:
        raise ValueError("S must be an even integer >= 4")
    M = equity_matrix.apply(pd.to_numeric, errors="coerce").sort_index()
    rets = M.pct_change()
    rets = rets.dropna(how="all")
    t, n = rets.shape
    if t < S or n < 2:
        return {"pbo": float("nan"), "lambdas": [], "n_splits": 0, "note": "insufficient data"}

    fold_ids = np.repeat(np.arange(S), t // S)
    fold_ids = np.concatenate([fold_ids, np.full(t - len(fold_ids), S - 1, dtype=int)])
    lambdas: list[float] = []
    for combo in itertools.combinations(range(S), S // 2):
        is_mask = np.isin(fold_ids, list(combo))
        is_rets = rets.iloc[is_mask]
        oos_rets = rets.iloc[~is_mask]
        is_sr = _nan_sharpe(is_rets)
        oos_sr = _nan_sharpe(oos_rets)
        n_star = int(np.nanargmax(is_sr))
        order = np.argsort(oos_sr, kind="mergesort")
        rank = np.empty(n, dtype=int)
        rank[order] = np.arange(1, n + 1)
        r_out = int(rank[n_star])
        r_out = min(max(r_out, 1), n)
        lam = math.log(r_out / (n + 1 - r_out))
        lambdas.append(lam)
    lambdas_arr = np.asarray(lambdas, dtype=float)
    return {
        "pbo": round(float((lambdas_arr <= 0.0).mean()), 4),
        "lambdas": [round(float(x), 4) for x in lambdas_arr],
        "n_splits": int(len(lambdas_arr)),
        "n_trials": int(n),
    }


def monte_carlo(equity: pd.Series, n_sims: int = 500, block: int = 5, seed: int = 42) -> dict:
    """Block-bootstrap daily returns and report annual-return / max-DD percentiles."""
    rets = equity.pct_change().dropna().values
    if len(rets) < 10:
        return {}
    rng = random.Random(seed)
    n = len(rets)
    ann = []
    dd = []
    for _ in range(n_sims):
        blocks = []
        pos = 0
        while pos < n:
            start = rng.randint(0, n - block)
            blocks.extend(rets[start : start + block])
            pos += block
        sim = np.array(blocks[:n])
        nav = np.cumprod(1 + sim)
        ann.append(nav[-1] ** (252 / n) - 1)
        dd.append(float((nav / np.maximum.accumulate(nav) - 1).min()))
    return {
        "annual_return": {
            "p5": round(float(np.percentile(ann, 5)), 4),
            "p50": round(float(np.percentile(ann, 50)), 4),
            "p95": round(float(np.percentile(ann, 95)), 4),
        },
        "max_drawdown": {
            "p5": round(float(np.percentile(dd, 5)), 4),
            "p50": round(float(np.percentile(dd, 50)), 4),
            "p95": round(float(np.percentile(dd, 95)), 4),
        },
        "prob_positive": round(float(np.mean([a > 0 for a in ann])), 4),
    }


def walk_forward(
    panel: dict,
    strategy_fn,
    market: pd.Series,
    grid: list[dict],
    train_years: int = 3,
    test_years: int = 1,
    params: dict | None = None,
    cost_scenario: str = "conservative",
    monthly_trade_limit: float = 4.0,
    annual_turnover_limit: float = 30.0,
) -> dict:
    """Rolling train/validation with full-history warm-up.

    Indicators are computed once on the full close panel, so a test window is
    evaluated with the same signals as a production backtest (no cold-start
    truncation at each fold boundary). Each fold also returns its test equity
    curve for out-of-sample DSR/PSR/Monte-Carlo diagnostics.
    """
    first_sym = list(panel)[0]
    dates = sorted(panel[first_sym].set_index("date").index)
    closes_full = pd.DataFrame(
        {s: d.set_index("date")["close"] for s, d in panel.items()}
    ).sort_index()
    if market is None:
        market_full = closes_full.iloc[:, 0]
    else:
        market_full = market.reindex(closes_full.index)
    target_cache: dict[tuple, pd.DataFrame] = {}

    def targets_for(p: dict) -> pd.DataFrame:
        key = tuple(sorted((k, repr(v)) for k, v in p.items()))
        if key not in target_cache:
            target_cache[key] = strategy_fn(closes_full, market_full, p)
        return target_cache[key]

    start = dates[0]
    end = dates[-1]
    folds = []
    cursor = start
    while cursor + timedelta(days=int(train_years * 365.25)) < end:
        train_end = cursor + timedelta(days=int(train_years * 365.25))
        test_end = train_end + timedelta(days=int(test_years * 365.25))
        if test_end > end:
            break
        train_range = (cursor, train_end)
        test_range = (train_end + timedelta(days=1), test_end)

        best: dict | None = None
        best_metric = -1e9
        best_fallback: dict | None = None
        best_fallback_metric = -1e9
        for g in grid:
            p = {**(params or {}), **g}
            result = run_window(panel, targets_for(p), train_range, p, cost_scenario)
            metric = result["metrics"].get("annual_return", -1)
            m = result["metrics"]
            feasible = (
                float(m.get("monthly_trades", 99)) <= monthly_trade_limit
                and float(m.get("annual_turnover", 999)) <= annual_turnover_limit
            )
            if metric > best_metric:
                best_metric = metric
                best = g
            if feasible and metric > best_fallback_metric:
                best_fallback_metric = metric
                best_fallback = g
        if best_fallback is not None:
            best = best_fallback
            best_metric = best_fallback_metric
        p_best = {**(params or {}), **(best or {})}
        test_result = run_window(panel, targets_for(p_best), test_range, p_best, cost_scenario)
        test_equity = pd.Series(
            [x["equity"] for x in test_result.get("equity_curve", [])],
            index=pd.DatetimeIndex([x["date"] for x in test_result.get("equity_curve", [])]),
        )
        folds.append(
            {
                "train": (str(train_range[0].date()), str(train_range[1].date())),
                "test": (str(test_range[0].date()), str(test_range[1].date())),
                "best_params": best,
                "train_annual": round(best_metric, 4),
                "test": test_result["metrics"],
                "test_equity": [
                    {"date": str(d.date()), "equity": round(float(e), 4)}
                    for d, e in test_equity.items()
                ],
            }
        )
        cursor = train_end
    return {"folds": folds}


def run_window(panel, targets_full: pd.DataFrame, date_range, params, cost_scenario) -> dict:
    """Evaluate pre-computed full-history targets inside a date window."""
    start = pd.Timestamp(date_range[0])
    end = pd.Timestamp(date_range[1])
    sub = {}
    for sym, df in panel.items():
        sub[sym] = df[(df["date"] >= start) & (df["date"] <= end)].copy()
    sub = {s: d for s, d in sub.items() if not d.empty}
    if not sub:
        return {"metrics": {}, "equity_curve": [], "trades": []}
    idx = sub[list(sub)[0]].set_index("date").index
    targets = targets_full.reindex(index=idx).fillna(0)
    return run_backtest(sub, targets, params, cost_scenario)


def run_on_range(panel, strategy_fn, market, date_range, params, cost_scenario) -> dict:
    """Legacy cold-start evaluation (kept for compatibility; prefer walk_forward)."""
    start = pd.Timestamp(date_range[0])
    end = pd.Timestamp(date_range[1])
    sub = {}
    for sym, df in panel.items():
        sub[sym] = df[(df["date"] >= start) & (df["date"] <= end)].copy()
    sub = {s: d for s, d in sub.items() if not d.empty}
    if not sub:
        return {"metrics": {}, "equity_curve": []}
    closes = pd.DataFrame({s: d.set_index("date")["close"] for s, d in sub.items()}).sort_index()
    market_sub = market.reindex(closes.index)
    targets = strategy_fn(closes, market_sub, params)
    return run_backtest(sub, targets, params, cost_scenario)
