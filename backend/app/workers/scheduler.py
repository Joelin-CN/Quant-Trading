"""APScheduler jobs: collection, sentiment, signals, NAV recording."""

from __future__ import annotations

import logging

from apscheduler.schedulers.background import BackgroundScheduler

from app.core.config import get_settings

logger = logging.getLogger(__name__)
_scheduler: BackgroundScheduler | None = None


def run_daily_job() -> None:
    """15:35 after close: collect data, compute sentiment and signals."""
    from app.core.defaults import DEFAULT_POOL
    from app.core.db import get_session_factory
    from app.data.collector import collect_daily, collect_market_structure, collect_minute, collect_news
    from app.data.sentiment import compute_sentiment_snapshot
    from app.api.ws import broadcast_sync
    from app.services.signal_service import compute_signals
    from app.services.param_service import load_groups

    symbols = [p["symbol"] for p in DEFAULT_POOL]
    collect_daily(symbols)
    session = get_session_factory()()
    try:
        groups = load_groups(session)
        periods = [str(p) for p in groups.get("data", {}).get("minute_periods", [1, 5, 15, 30, 60])]
    finally:
        session.close()
    collect_minute(symbols, periods)
    collect_news(symbols)
    structure = collect_market_structure()
    session = get_session_factory()()
    try:
        compute_sentiment_snapshot(session, structure)
        broadcast_sync("sentiment_update", {})
        result = compute_signals(session, broadcast=broadcast_sync)
        logger.info("daily job done: %s", result)
    finally:
        session.close()


def run_morning_job() -> None:
    """09:15 pre-market: sentiment snapshot + risk notification."""
    from app.core.db import get_session_factory
    from app.data.collector import collect_market_structure
    from app.data.sentiment import compute_sentiment_snapshot
    from app.risk.engine import RiskEngine
    from app.services.notification_service import notify

    session = get_session_factory()()
    try:
        structure = collect_market_structure()
        snap = compute_sentiment_snapshot(session, structure)
        risk = RiskEngine(session)
        status = risk.status()
        notify(session, "盘前情绪与风控", f"综合情绪 {snap['score']}；持仓 {len(status['positions'])} 只", "info")
    finally:
        session.close()


def run_nav_job() -> None:
    """16:00 record NAV snapshot."""
    from app.core.db import get_session_factory
    from app.execution.paper import PaperEngine

    session = get_session_factory()()
    try:
        PaperEngine(session)._refresh_valuations()
        PaperEngine(session)._record_nav()
        session.commit()
    finally:
        session.close()


def start_scheduler() -> BackgroundScheduler | None:
    global _scheduler
    settings = get_settings()
    if settings.app_env == "test":
        return None
    if _scheduler and _scheduler.running:
        return _scheduler
    scheduler = BackgroundScheduler(timezone="Asia/Shanghai")
    scheduler.add_job(run_daily_job, "cron", hour=15, minute=35, id="daily_collect", replace_existing=True)
    scheduler.add_job(run_morning_job, "cron", hour=9, minute=15, id="morning_sentiment", replace_existing=True)
    scheduler.add_job(run_nav_job, "cron", hour=16, minute=0, id="nav_record", replace_existing=True)
    scheduler.start()
    _scheduler = scheduler
    logger.info("APScheduler started: daily 15:35, morning 09:15, nav 16:00")
    return scheduler


def stop_scheduler() -> None:
    global _scheduler
    if _scheduler and _scheduler.running:
        _scheduler.shutdown(wait=False)
        _scheduler = None

