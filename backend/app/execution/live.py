"""Live broker integration placeholder (not implemented by design)."""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


class LiveBroker:
    """Reserved for real broker integration.

    Plan constraint: automatic signals + paper validation only; live trading is
    intentionally not implemented. A future broker adapter can implement
    `place_order(side, symbol, qty, price)` here.
    """

    enabled: bool = False

    def place_order(self, side: str, symbol: str, qty: int, price: float | None = None) -> None:
        raise NotImplementedError("Live trading is out of scope; use the paper engine.")

