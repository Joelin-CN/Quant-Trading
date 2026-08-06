"""Configurable risk engine: position cap, stop-loss, circuit breaker.

Computed per account mode ("paper" | "live"); live mode is gated by the
live-service hard switches before any order is accepted.
"""

from __future__ import annotations

from typing import ClassVar

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import LiveAccount, LivePosition, PaperAccount, PaperPosition
from app.services.param_service import load_groups


class RiskEngine:
    _MODELS: ClassVar[dict[str, tuple[type, type]]] = {
        "paper": (PaperAccount, PaperPosition),
        "live": (LiveAccount, LivePosition),
    }

    def __init__(self, session: Session, mode: str = "paper"):
        if mode not in self._MODELS:
            raise ValueError(f"unknown risk mode: {mode}")
        self.session = session
        self.mode = mode
        self.account_model, self.position_model = self._MODELS[mode]
        groups = load_groups(session)
        self.risk = groups.get("risk", {})
        self.strategy = groups.get("strategy", {})

    @property
    def max_position_pct(self) -> float:
        return float(self.risk.get("max_position_pct", 0.60))

    @property
    def stop_loss_pct(self) -> float:
        return float(self.risk.get("stop_loss_pct", 0.08))

    @property
    def circuit_breaker_pct(self) -> float:
        return float(self.risk.get("circuit_breaker_pct", 0.15))

    @property
    def max_holdings(self) -> int:
        return int(self.risk.get("max_holdings", 2))

    def account(self):
        acc = self.session.execute(select(self.account_model).order_by(self.account_model.id)).scalars().first()
        if acc is None:
            acc = self.account_model(initial_capital=1000.0, cash=1000.0, equity=1000.0, nav=1.0)
            self.session.add(acc)
            self.session.commit()
        return acc

    def equity(self) -> float:
        acc = self.account()
        market_value = self._market_value()
        return acc.cash + market_value

    def circuit_breaker_triggered(self) -> bool:
        acc = self.account()
        return self.equity() <= acc.initial_capital * (1.0 - self.circuit_breaker_pct)

    def stop_loss_triggered(self) -> list[dict]:
        """Positions whose latest price is at/below stop-loss line."""
        triggered = []
        for pos in self.session.execute(select(self.position_model)).scalars():
            if pos.qty <= 0:
                continue
            if pos.stop_loss_price > 0 and pos.market_price <= pos.stop_loss_price:
                triggered.append(
                    {"symbol": pos.symbol, "name": pos.symbol_name, "stop_loss_price": pos.stop_loss_price,
                     "market_price": pos.market_price}
                )
        return triggered

    def position_check(self, symbol: str, qty: int, price: float) -> tuple[bool, str]:
        """Return (allowed, note) for opening/adding a position."""
        equity = self.equity()
        held = sum(1 for p in self.session.execute(select(self.position_model)).scalars() if p.qty > 0)
        current = self.session.execute(
            select(self.position_model).where(self.position_model.symbol == symbol)
        ).scalar_one_or_none()
        if (current is None or current.qty == 0) and held >= self.max_holdings:
            return False, f"max holdings {self.max_holdings} reached"
        value = qty * price
        if value / equity > self.max_position_pct:
            return False, f"position {value/equity:.1%} exceeds cap {self.max_position_pct:.0%}"
        if self.circuit_breaker_triggered():
            return False, "circuit breaker active"
        return True, "ok"

    def _market_value(self) -> float:
        value = 0.0
        for pos in self.session.execute(select(self.position_model)).scalars():
            value += pos.qty * pos.market_price
        return value

    def status(self) -> dict:
        positions = []
        for pos in self.session.execute(select(self.position_model)).scalars():
            if pos.qty <= 0:
                continue
            market_value = pos.qty * pos.market_price
            pnl = market_value - pos.qty * pos.avg_cost
            positions.append(
                {
                    "symbol": pos.symbol,
                    "symbol_name": pos.symbol_name,
                    "qty": pos.qty,
                    "avg_cost": round(pos.avg_cost, 4),
                    "market_price": round(pos.market_price, 4),
                    "market_value": round(market_value, 2),
                    "pnl": round(pnl, 2),
                    "pnl_pct": round(pnl / max(pos.qty * pos.avg_cost, 1e-9), 4),
                    "stop_loss_price": round(pos.stop_loss_price, 4),
                }
            )
        notes = []
        if self.circuit_breaker_triggered():
            notes.append(f"circuit breaker triggered (equity <= {self.circuit_breaker_pct:.0%} drawdown)")
        for t in self.stop_loss_triggered():
            notes.append(f"stop-loss hit: {t['symbol']} {t['name']}")
        return {
            "max_position_pct": self.max_position_pct,
            "stop_loss_pct": self.stop_loss_pct,
            "circuit_breaker_pct": self.circuit_breaker_pct,
            "positions": positions,
            "circuit_breaker_triggered": self.circuit_breaker_triggered(),
            "notes": notes,
        }
