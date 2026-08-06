"""Run strategy validation: full-period backtests, grid, WFO, DSR/PSR, PBO,
Monte Carlo, and segment robustness.

Usage (from backend/):
    python scripts/run_validation.py [--cost-scenario optimistic] [--random-n 100]
                                     [--pbo-splits 8] [--params-source default]
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from datetime import datetime
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

import pandas as pd  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.core.defaults import DEFAULT_PARAMS, DEFAULT_POOL  # noqa: E402
from app.data.store import read_daily  # noqa: E402
from app.strategies import strategies as strat  # noqa: E402
from app.strategies.backtest import run_backtest  # noqa: E402
from app.strategies.validation import (  # noqa: E402
    _sharpe_from_equity,
    dsr,
    monte_carlo,
    pbo,
    psr,
    walk_forward,
)

POOL = [p["symbol"] for p in DEFAULT_POOL]
MONEY_MARKET_BENCHMARK = 0.02
MONTHLY_TRADE_LIMIT = 4.0
ANNUAL_TURNOVER_LIMIT = 30.0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run strategy validation suite")
    parser.add_argument("--cost-scenario", default="optimistic", choices=["optimistic", "conservative"])
    parser.add_argument("--random-n", type=int, default=100)
    parser.add_argument("--pbo-splits", type=int, default=8)
    parser.add_argument("--params-source", default="default", choices=["default", "db"])
    parser.add_argument("--start", default="2019-01-01")
    return parser.parse_args()


def load_panel(start: str | None = None) -> dict:
    panel = {}
    for symbol in POOL:
        df = read_daily(symbol)
        if df.empty:
            continue
        df = df.copy()
        df["date"] = pd.to_datetime(df["date"])
        if start:
            df = df[df["date"] >= start]
        panel[symbol] = df.reset_index(drop=True)
    return panel


def load_base_params(args: argparse.Namespace) -> dict:
    if args.params_source == "db":
        try:
            from app.core.db import get_session_factory
            from app.services.param_service import load_groups

            session = get_session_factory()()
            groups = load_groups(session)
            session.close()
            return {**DEFAULT_PARAMS["strategy"], **groups.get("strategy", {}), **groups.get("risk", {})}
        except Exception as exc:  # pragma: no cover - DB may be offline
            print(f"DB params unavailable ({exc}); falling back to defaults")
    return {**DEFAULT_PARAMS["strategy"], **DEFAULT_PARAMS["risk"]}


def _equity_series(result: dict) -> pd.Series:
    return pd.Series(
        [x["equity"] for x in result["equity_curve"]],
        index=pd.DatetimeIndex([x["date"] for x in result["equity_curve"]]),
    )


def _feasible(metrics: dict) -> bool:
    return (
        float(metrics.get("monthly_trades", 99)) <= MONTHLY_TRADE_LIMIT
        and float(metrics.get("annual_turnover", 999)) <= ANNUAL_TURNOVER_LIMIT
    )


def _oos_chain(folds: list[dict]) -> pd.Series:
    """Chain per-fold test equity (each starts at initial capital) into one OOS curve."""
    chunks = []
    prev_end = 1000.0
    for fold in folds:
        eq = pd.Series(
            [x["equity"] for x in fold.get("test_equity", [])],
            index=pd.DatetimeIndex([x["date"] for x in fold.get("test_equity", [])]),
        )
        if eq.empty:
            continue
        chained = eq * (prev_end / 1000.0)
        chunks.append(chained)
        prev_end = float(chained.iloc[-1])
    if not chunks:
        return pd.Series(dtype=float)
    return pd.concat(chunks).pipe(lambda s: s[~s.index.duplicated(keep="first")])


def main() -> None:
    args = parse_args()
    settings = get_settings()
    main_scenario = args.cost_scenario
    stress_scenario = "conservative" if main_scenario == "optimistic" else "optimistic"
    panel = load_panel(args.start)
    print(f"Panel symbols: {len(panel)}; dates {min(d['date'].min() for d in panel.values())} -> "
          f"{max(d['date'].max() for d in panel.values())}")
    closes = pd.DataFrame({s: d.set_index("date")["close"] for s, d in panel.items()}).sort_index()
    market = closes["510300"]
    base_params = load_base_params(args)

    report: dict = {
        "schema_version": 2,
        "run_time": datetime.now().isoformat(),
        "pool": POOL,
        "main_cost_scenario": main_scenario,
        "money_market_benchmark": MONEY_MARKET_BENCHMARK,
        "constraints": {"monthly_trades_max": MONTHLY_TRADE_LIMIT, "annual_turnover_max": ANNUAL_TURNOVER_LIMIT},
        "full": {},
        "grid": {},
        "sensitivity": {},
        "walk_forward": {},
        "random_baseline": {},
        "pbo": {},
        "segments": {},
        "convergence": {},
    }

    # 1. Full-period backtests for all strategies, main + stress scenarios.
    strategy_fns = {
        "S0_dual_ma": lambda c, m, p: strat.s0_dual_ma(c, p),
        "S1_dual_momentum": lambda c, m, p: strat.s1_dual_momentum(c, m, p),
        "S2_risk_adjusted": lambda c, m, p: strat.s2_risk_adjusted_momentum(c, m, p),
        "S3_multi_period": lambda c, m, p: strat.s3_multi_period_momentum(c, m, p),
    }
    for name, fn in strategy_fns.items():
        targets = fn(closes, market, base_params)
        for scenario in (main_scenario, stress_scenario):
            result = run_backtest(panel, targets, base_params, scenario)
            eq = _equity_series(result)
            report["full"][f"{name}_{scenario}"] = {
                "metrics": result["metrics"],
                "years": result["years"],
                "psr_vs_mm": round(psr(eq, MONEY_MARKET_BENCHMARK), 4),
                "risk_overlay": result.get("risk_overlay"),
            }
        print(f"{name}: main={report['full'][f'{name}_{main_scenario}']['metrics'].get('annual_return')} "
              f"stress={report['full'][f'{name}_{stress_scenario}']['metrics'].get('annual_return')}")

    # 2. Parameter grid (S1) under the main cost scenario, feasibility-filtered.
    grid = [
        {"momentum_fast": mf, "trend_ma": tm, "trend_ma_long": 60}
        for mf in (10, 15, 20, 30, 60)
        for tm in (10, 20, 30, 60, 120)
    ]
    grid_results: dict[tuple, dict] = {}
    grid_equity: dict[tuple, pd.Series] = {}
    for g in grid:
        p = {**base_params, **g}
        targets = strat.s1_dual_momentum(closes, market, p)
        res = run_backtest(panel, targets, p, main_scenario)
        grid_results[tuple(g.values())] = res["metrics"]
        grid_equity[tuple(g.values())] = _equity_series(res)
    feasible = {k: v for k, v in grid_results.items() if _feasible(v)}
    best_pool = feasible if feasible else grid_results
    best_key = max(best_pool, key=lambda k: best_pool[k].get("annual_return", -9))
    best_params = dict(zip(("momentum_fast", "trend_ma", "trend_ma_long"), best_key))
    report["grid"]["best_params"] = best_params
    report["grid"]["best_metrics"] = grid_results[best_key]
    report["grid"]["best_feasible"] = bool(feasible)
    report["grid"]["n_feasible"] = len(feasible)
    report["grid"]["heatmap"] = {
        f"mf{row[0]}_ma{row[1]}": {
            "annual_return": m["annual_return"], "max_drawdown": m["max_drawdown"],
            "monthly_trades": m["monthly_trades"], "annual_turnover": m["annual_turnover"],
            "feasible": _feasible(m),
        }
        for row, m in grid_results.items()
    }

    # 3. Cost / slippage sensitivity around best params (main scenario).
    for slip in (0.0005, 0.001, 0.0015):
        p = {**base_params, **best_params, "slippage": slip}
        targets = strat.s1_dual_momentum(closes, market, p)
        res = run_backtest(panel, targets, p, main_scenario)
        report["sensitivity"][f"{main_scenario}_slip{slip}"] = res["metrics"]

    # 4. Walk-forward with full-history warm-up (main scenario).
    wf_grid = [
        {"momentum_fast": mf, "trend_ma": tm, "trend_ma_long": 60}
        for mf in (10, 20, 30)
        for tm in (10, 20, 30)
    ]
    report["walk_forward"] = walk_forward(
        panel, strat.s1_dual_momentum, market, wf_grid,
        params=base_params, cost_scenario=main_scenario,
    )

    # 5. Random parameter baseline (main scenario).
    rng = random.Random(7)
    rand_annuals = []
    rand_drawdowns = []
    for _ in range(args.random_n):
        g = {
            "momentum_fast": rng.choice([5, 10, 15, 20, 25, 30, 40, 60]),
            "trend_ma": rng.choice([5, 10, 20, 30, 60, 90, 120]),
            "trend_ma_long": rng.choice([30, 60, 120]),
        }
        p = {**base_params, **g}
        targets = strat.s1_dual_momentum(closes, market, p)
        res = run_backtest(panel, targets, p, main_scenario)
        rand_annuals.append(res["metrics"].get("annual_return", -1))
        rand_drawdowns.append(res["metrics"].get("max_drawdown", -1))
    report["random_baseline"] = {
        "n": len(rand_annuals),
        "annual_mean": round(sum(rand_annuals) / max(len(rand_annuals), 1), 4),
        "annual_p90": round(sorted(rand_annuals)[int(len(rand_annuals) * 0.9) - 1], 4) if rand_annuals else None,
        "best_grid_annual": grid_results[best_key]["annual_return"],
    }

    # 6. PBO / CSCV on the grid trial equity matrix (main scenario).
    all_dates = sorted({d for eq in grid_equity.values() for d in eq.index})
    equity_matrix = pd.DataFrame(
        {key: eq.reindex(all_dates) for key, eq in grid_equity.items()}
    )
    report["pbo"] = pbo(equity_matrix, S=args.pbo_splits)

    # 7. Segment robustness (best params, main + stress).
    segments = {
        "bull_2019_2021": ("2019-01-01", "2021-12-31"),
        "bear_2022_2023": ("2022-01-01", "2023-12-31"),
        "recovery_2024_2026": ("2024-01-01", "2026-12-31"),
    }
    p_best = {**base_params, **best_params}
    for seg_name, (s, e) in segments.items():
        sub = {sym: df[(df["date"] >= s) & (df["date"] <= e)] for sym, df in panel.items()}
        sub = {sym: d for sym, d in sub.items() if not d.empty}
        if not sub:
            report["segments"][seg_name] = {"empty": True}
            continue
        sub_closes = pd.DataFrame({sym: d.set_index("date")["close"] for sym, d in sub.items()}).sort_index()
        sub_market = sub_closes["510300"]
        targets = strat.s1_dual_momentum(sub_closes, sub_market, p_best)
        report["segments"][seg_name] = {
            scenario: run_backtest(sub, targets, p_best, scenario)["metrics"]
            for scenario in (main_scenario, stress_scenario)
        }

    # 8. OOS convergence statistics on the chained WFO equity (main scenario).
    oos_equity = _oos_chain(report["walk_forward"]["folds"])
    trial_sharpes = [_sharpe_from_equity(eq) for eq in grid_equity.values()]
    if len(oos_equity) > 1:
        oos_annual = float(
            (oos_equity.iloc[-1] / oos_equity.iloc[0]) ** (252.0 / max(len(oos_equity) - 1, 1)) - 1.0
        )
        oos_psr_mm = psr(oos_equity, MONEY_MARKET_BENCHMARK)
        oos_dsr = dsr(oos_equity, n_trials=len(grid_results), trial_sharpes=trial_sharpes)
        oos_mc = monte_carlo(oos_equity, n_sims=300)
    else:
        oos_annual, oos_psr_mm, oos_dsr, oos_mc = 0.0, 0.0, 0.0, {}
    bear = report["segments"].get("bear_2022_2023", {}).get(main_scenario, {})
    flatness = _neighborhood_flatness(grid_results, best_key)
    constraints = {
        "monthly_trades": grid_results[best_key]["monthly_trades"],
        "annual_turnover": grid_results[best_key]["annual_turnover"],
    }
    report["convergence"] = {
        "oos_annual_return": round(oos_annual, 4),
        "oos_psr_money_market": round(oos_psr_mm, 4),
        "oos_dsr": round(oos_dsr, 4),
        "oos_monte_carlo": oos_mc,
        "pbo": report["pbo"].get("pbo"),
        "neighborhood": flatness,
        "constraints": constraints,
        "criteria": {
            "oos_annual_above_benchmark_2pct": bool(oos_annual > MONEY_MARKET_BENCHMARK + 0.02),
            "neighborhood_flatness_lt_15pct": bool(flatness.get("flatness_ok")),
            "bear_max_drawdown_gt_minus_40pct": bool(bear.get("max_drawdown", -1.0) > -0.40),
            "constraints_ok": bool(_feasible(grid_results[best_key])),
        },
    }

    out_dir = settings.resolved_data_dir / "backtest"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "validation_results.json"
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(f"Wrote {out_path}")
    print("BEST:", best_params, grid_results[best_key])
    print("CONVERGENCE:", report["convergence"])


def _neighborhood_flatness(grid_results: dict, best_key: tuple) -> dict:
    """Relative performance difference between best and its immediate neighbors."""
    best_annual = grid_results[best_key]["annual_return"]
    mf, tm, _ = best_key
    neighbors = [
        k for k in grid_results
        if abs(k[0] - mf) <= 5 and abs(k[1] - tm) <= 10 and k != best_key
    ]
    if not neighbors:
        return {"flatness_ok": True, "detail": "no neighbors"}
    neighbor_annuals = [grid_results[k]["annual_return"] for k in neighbors]
    mean_neighbor = sum(neighbor_annuals) / len(neighbor_annuals)
    rel_diff = abs(best_annual - mean_neighbor) / max(abs(best_annual), 1e-9)
    return {
        "best_annual": round(best_annual, 4),
        "neighbor_mean": round(mean_neighbor, 4),
        "rel_diff": round(rel_diff, 4),
        "flatness_ok": rel_diff < 0.15,
    }


if __name__ == "__main__":
    main()
