"""Trading-mode schemas."""

from typing import Literal

from pydantic import BaseModel

TradingMode = Literal["paper", "live"]


class TradingModeInfo(BaseModel):
    current: TradingMode
    available: list[TradingMode]
    live_enabled: bool
