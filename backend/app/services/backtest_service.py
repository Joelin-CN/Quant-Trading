"""Backtest run persistence service."""

from __future__ import annotations

import json
from datetime import datetime

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.defaults import DEFAULT_POOL
from app.data.store import read_daily
from app.models import BacktestRun
from app.services.param_service import load_groups
from app.strategies.backtest import run_backtest
from app.strategies.strategies import s1_dual_momentum


def run(session: Session, overrides: dict | None = None, cost_scenario: str | None = None) -> int:
    groups = load_groups(session)
    params = {**groups["strategy"], **groups.get("risk", {}), **(overrides or {})}
    scenario = cost_scenario or str(params.get("fee_scenario", "optimistic"))
    panel = {}
    for p in DEFAULT_POOL:
        df = read_daily(p["symbol"])
        if not df.empty:
            panel[p["symbol"]] = df
    closes = pd.DataFrame({s: d.set_index("date")["close"] for s, d in panel.items()}).sort_index()
    market = closes["510300"] if "510300" in closes else closes.iloc[:, 0]
    targets = s1_dual_momentum(closes, market, params)
    result = run_backtest(panel, targets, params, scenario)
    row = BacktestRun(
        params_json=params,
        result_json=result,
        cost_scenario=scenario,
        status="done",
    )
    session.add(row)
    session.commit()
    return row.id


def get_result(session: Session, run_id: int) -> BacktestRun | None:
    return session.get(BacktestRun, run_id)
