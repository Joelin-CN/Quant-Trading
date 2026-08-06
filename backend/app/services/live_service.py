"""Live-trading placeholder service with hard safety guards.

The live channel is gated by ``LIVE_ENABLED`` (config). Every operation also
enforces the trading session, circuit-breaker, and per-account audit rules.
Orders are recorded as clearly-labeled demo placeholders until a real broker
adapter lands (Phase 2+).
"""

from __future__ import annotations

from datetime import UTC, datetime, time, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import LiveAccount, LiveOrder, LivePosition, Signal
from app.risk.engine import RiskEngine
from app.services import audit_service

CN_TZ = timezone(timedelta(hours=8))


def _now() -> datetime:
    """Current wall-clock time in Asia/Shanghai (patchable in tests)."""
    return datetime.now(UTC).astimezone(CN_TZ)


def _is_trading_session(now: datetime | None = None) -> bool:
    now = now or _now()
    if now.weekday() >= 5:
        return False
    t = now.time()
    return (time(9, 30) <= t <= time(11, 30)) or (time(13, 0) <= t <= time(15, 0))


def require_live_enabled() -> None:
    from app.core.config import get_settings

    if not get_settings().live_enabled:
        raise HTTPException(status_code=403, detail="live trading is not enabled")


def ensure_account(session: Session) -> LiveAccount:
    acc = session.execute(select(LiveAccount).order_by(LiveAccount.id)).scalars().first()
    if acc is None:
        acc = LiveAccount(initial_capital=1000.0, cash=1000.0, equity=1000.0, nav=1.0)
        session.add(acc)
        session.commit()
    return acc


def account(session: Session) -> dict:
    acc = ensure_account(session)
    return {
        "initial_capital": acc.initial_capital,
        "cash": acc.cash,
        "equity": acc.equity,
        "nav": acc.nav,
        "demo": True,
    }


def positions(session: Session) -> list[dict]:
    return [
        {
            "symbol": p.symbol,
            "symbol_name": p.symbol_name,
            "qty": p.qty,
            "avg_cost": round(p.avg_cost, 4),
            "market_price": round(p.market_price, 4),
            "market_value": round(p.qty * p.market_price, 2),
            "pnl": round(p.qty * p.market_price - p.qty * p.avg_cost, 2),
            "pnl_pct": round((p.market_price / p.avg_cost - 1.0) if p.avg_cost else 0.0, 4),
            "stop_loss_price": round(p.stop_loss_price, 4),
        }
        for p in session.execute(select(LivePosition)).scalars()
        if p.qty > 0
    ]


def orders(session: Session) -> list[dict]:
    return list(
        session.execute(
            select(LiveOrder).order_by(LiveOrder.created_at.desc()).limit(100)
        ).scalars()
    )


def performance(session: Session) -> dict:
    """Live performance (placeholder): no NAV history until a broker fills."""
    return {}


def confirm_live(session: Session, signal: Signal, decision: str) -> dict:
    """Confirm/reject a signal on the live channel (demo placeholder)."""
    if not _is_trading_session():
        audit_service.log(
            session,
            "signal_confirm_blocked",
            {
                "signal_id": signal.id,
                "symbol": signal.symbol,
                "mode": "live",
                "reason": "outside trading session",
            },
        )
        raise HTTPException(status_code=403, detail="trading session closed (09:30-11:30 / 13:00-15:00 CST)")
    risk = RiskEngine(session, mode="live")
    if risk.circuit_breaker_triggered():
        audit_service.log(
            session,
            "signal_confirm_blocked",
            {
                "signal_id": signal.id,
                "symbol": signal.symbol,
                "mode": "live",
                "reason": "circuit breaker active",
            },
        )
        raise HTTPException(status_code=403, detail="circuit breaker active; live orders blocked")
    acc = ensure_account(session)
    now_utc = datetime.now(UTC).replace(tzinfo=None)
    if decision == "reject":
        signal.status = "rejected"
        signal.confirmed_at = now_utc
        session.commit()
        audit_service.log(
            session,
            "signal_reject",
            {"signal_id": signal.id, "symbol": signal.symbol, "mode": "live", "account": acc.id},
        )
        return {"status": "rejected", "id": signal.id, "mode": "live", "demo": True}
    est_price = round(signal.est_cost / 100.0, 4) if signal.est_cost else 0.0
    order = LiveOrder(
        signal_id=signal.id,
        symbol=signal.symbol,
        side=signal.action,
        price=est_price,
        qty=100,
        fee=0.0,
        status="demo_pending",
    )
    session.add(order)
    signal.status = "confirmed"
    signal.confirmed_at = now_utc
    session.commit()
    audit_service.log(
        session,
        "signal_confirm",
        {
            "signal_id": signal.id,
            "symbol": signal.symbol,
            "mode": "live",
            "account": acc.id,
            "order_id": order.id,
            "demo": True,
        },
    )
    return {
        "status": "confirmed",
        "id": signal.id,
        "mode": "live",
        "demo": True,
        "order_id": order.id,
        "note": "placeholder order; broker integration pending",
    }
