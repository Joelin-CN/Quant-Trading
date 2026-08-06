"""Live broker adapter interface (placeholder, not implemented by design)."""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from typing import Any

logger = logging.getLogger(__name__)


class LiveBroker(ABC):
    """Adapter interface for a real broker integration (Phase 2+).

    Plan constraint: automatic signals + paper validation only; live trading is
    intentionally not implemented yet. A concrete adapter must provide order
    placement and account/position reads.
    """

    enabled: bool = False

    @abstractmethod
    def place_order(
        self, side: str, symbol: str, qty: int, price: float | None = None
    ) -> dict[str, Any]:
        """Place a live order and return the broker order payload."""

    @abstractmethod
    def get_account(self) -> dict[str, Any]:
        """Return the live account snapshot."""

    @abstractmethod
    def get_positions(self) -> list[dict[str, Any]]:
        """Return current live positions."""


class LiveBrokerPlaceholder(LiveBroker):
    """Stand-in that always raises; keeps live routes safe until a real adapter lands."""

    def place_order(
        self, side: str, symbol: str, qty: int, price: float | None = None
    ) -> dict[str, Any]:
        raise NotImplementedError("Live trading is out of scope; use the paper engine.")

    def get_account(self) -> dict[str, Any]:
        raise NotImplementedError("Live trading is out of scope.")

    def get_positions(self) -> list[dict[str, Any]]:
        raise NotImplementedError("Live trading is out of scope.")
