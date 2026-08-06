"""Trading-mode routes."""

from fastapi import APIRouter

from app.core.config import get_settings
from app.schemas.trading import TradingMode, TradingModeInfo

router = APIRouter(prefix="/trading", tags=["trading"])


@router.get("/mode", response_model=TradingModeInfo)
def trading_mode() -> TradingModeInfo:
    settings = get_settings()
    available: list[TradingMode] = ["paper"]
    if settings.live_enabled:
        available.append("live")
    current: TradingMode = settings.trading_mode if settings.trading_mode in available else "paper"
    return TradingModeInfo(
        current=current,
        available=available,
        live_enabled=settings.live_enabled,
    )
