"""Strategy-optimization run persistence service (async worker thread)."""

from __future__ import annotations

import logging
import threading

from sqlalchemy.orm import Session

from app.core.db import get_session_factory
from app.core.defaults import DEFAULT_POOL
from app.data.store import read_daily
from app.models import OptimizationRun
from app.services.param_service import load_groups
from app.strategies.optimize import run_optimize
from app.strategies.strategies import (
    s0_dual_ma,
    s1_dual_momentum,
    s2_risk_adjusted_momentum,
    s3_multi_period_momentum,
)

STRATEGY_REGISTRY = {
    "s0_dual_ma": s0_dual_ma,
    "s1_dual_momentum": s1_dual_momentum,
    "s2_risk_adjusted_momentum": s2_risk_adjusted_momentum,
    "s3_multi_period_momentum": s3_multi_period_momentum,
}

logger = logging.getLogger(__name__)


def _load_panel() -> dict:
    panel = {}
    for p in DEFAULT_POOL:
        df = read_daily(p["symbol"])
        if not df.empty:
            panel[p["symbol"]] = df
    return panel


def submit(session: Session, request) -> int:
    """Persist a running optimization and dispatch a worker thread."""
    if request.strategy not in STRATEGY_REGISTRY:
        raise ValueError(f"unknown strategy: {request.strategy}")
    row = OptimizationRun(
        request_json=request.model_dump(mode="json"),
        result_json={},
        status="running",
    )
    session.add(row)
    session.commit()
    run_id = row.id
    threading.Thread(
        target=_run_job,
        args=(run_id, request),
        name=f"optimize-{run_id}",
        daemon=True,
    ).start()
    return run_id


def _run_job(run_id: int, request) -> None:
    session = get_session_factory()()
    try:
        result = _execute(session, request)
        row = session.get(OptimizationRun, run_id)
        row.result_json = result
        row.status = result.get("status", "done")
        session.commit()
    except Exception as exc:
        session.rollback()
        logger.exception("optimization run %s failed", run_id)
        row = session.get(OptimizationRun, run_id)
        row.status = "failed"
        row.result_json = {"status": "failed", "error": str(exc)[:500]}
        session.commit()
    finally:
        session.close()


def _execute(session: Session, request) -> dict:
    """Run the search synchronously (used by the worker thread)."""
    strategy_fn = STRATEGY_REGISTRY[request.strategy]
    panel = _load_panel()
    if not panel:
        raise ValueError("no market data available under data/market/daily")
    groups = load_groups(session)
    base_params = {**groups["strategy"], **groups.get("risk", {}), **(request.params or {})}
    holdout_range = None
    if request.holdout_start is not None and request.holdout_end is not None:
        holdout_range = (request.holdout_start, request.holdout_end)
    result = run_optimize(
        panel=panel,
        strategy_fn=strategy_fn,
        param_space=request.param_space,
        train_range=(request.train_start, request.train_end),
        valid_range=(request.valid_start, request.valid_end),
        budget=request.budget,
        seed=request.seed,
        penalty=request.penalty,
        min_train_trades=request.min_train_trades,
        min_valid_trades=request.min_valid_trades,
        params=base_params,
        cost_scenario=request.cost_scenario,
        holdout_range=holdout_range,
    )
    return result


def get_result(session: Session, run_id: int) -> OptimizationRun | None:
    return session.get(OptimizationRun, run_id)
