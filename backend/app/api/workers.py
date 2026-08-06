"""Manual job triggers for demo / e2e verification."""

from fastapi import APIRouter, HTTPException

from app.workers.scheduler import run_daily_job, run_morning_job, run_nav_job

router = APIRouter(prefix="/workers", tags=["workers"])


@router.post("/run")
def run_job(job: str):
    jobs = {
        "collect": run_daily_job,
        "sentiment": run_morning_job,
        "signals": run_daily_job,
        "fill_pending": _fill_pending,
        "nav": run_nav_job,
    }
    fn = jobs.get(job)
    if fn is None:
        raise HTTPException(status_code=404, detail=f"unknown job: {job}")
    result = fn()
    return {"job": job, "result": result}


def _fill_pending():
    from app.core.db import get_session_factory
    from app.execution.paper import PaperEngine

    session = get_session_factory()()
    try:
        return PaperEngine(session).fill_pending()
    finally:
        session.close()

