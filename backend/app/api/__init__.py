"""API routers."""

from fastapi import APIRouter

from app.api.backtest import router as backtest_router
from app.api.health import router as health_router
from app.api.live import router as live_router
from app.api.market import router as market_router
from app.api.notifications import router as notifications_router
from app.api.paper import router as paper_router
from app.api.params import router as params_router
from app.api.risk import router as risk_router
from app.api.sentiment import router as sentiment_router
from app.api.signals import router as signals_router
from app.api.trading import router as trading_router
from app.api.ws import router as ws_router
from app.api.workers import router as workers_router

api_router = APIRouter()
api_router.include_router(health_router, tags=["system"])
api_router.include_router(market_router)
api_router.include_router(sentiment_router)
api_router.include_router(params_router)
api_router.include_router(signals_router)
api_router.include_router(paper_router)
api_router.include_router(backtest_router)
api_router.include_router(risk_router)
api_router.include_router(notifications_router)
api_router.include_router(workers_router)
api_router.include_router(ws_router)
api_router.include_router(trading_router)
api_router.include_router(live_router)
