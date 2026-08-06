"""Backtest routes."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.schemas.backtest import (
    BacktestResult,
    BacktestRunRequest,
    BacktestRunResponse,
    OptimizeRequest,
    OptimizeResponse,
    OptimizeResult,
)
from app.services import backtest_service, optimize_service

router = APIRouter(prefix="/backtest", tags=["backtest"])


@router.post("/run", response_model=BacktestRunResponse)
def run_backtest(body: BacktestRunRequest, db: Session = Depends(get_db)):
    run_id = backtest_service.run(db, body.params_overrides, body.cost_scenario)
    return {"run_id": run_id}


@router.get("/results/{run_id}", response_model=BacktestResult)
def results(run_id: int, db: Session = Depends(get_db)):
    row = backtest_service.get_result(db, run_id)
    if row is None:
        raise HTTPException(status_code=404, detail="run not found")
    return {
        "run_id": row.id,
        "status": row.status,
        "metrics": row.result_json.get("metrics", {}),
        "equity_curve": row.result_json.get("equity_curve", []),
        "trades": row.result_json.get("trades", []),
        "created_at": row.created_at.isoformat(),
    }


@router.post("/optimize", response_model=OptimizeResponse)
def optimize(body: OptimizeRequest, db: Session = Depends(get_db)):
    try:
        run_id = optimize_service.submit(db, body)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"run_id": run_id}


@router.get("/optimize/{run_id}", response_model=OptimizeResult)
def optimize_result(run_id: int, db: Session = Depends(get_db)):
    row = optimize_service.get_result(db, run_id)
    if row is None:
        raise HTTPException(status_code=404, detail="optimization run not found")
    return {
        "run_id": row.id,
        "status": row.status,
        "result": row.result_json,
        "created_at": row.created_at.isoformat(),
    }
