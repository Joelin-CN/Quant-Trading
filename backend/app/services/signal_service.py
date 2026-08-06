"""Signal generation: strategy targets + risk overlays."""

from __future__ import annotations

import logging
from datetime import date

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.defaults import DEFAULT_POOL
from app.data.store import read_daily
from app.execution.paper import PaperEngine
from app.models import EtfPool, PaperPosition, Signal
from app.risk.engine import RiskEngine
from app.services.notification_service import notify
from app.services.param_service import load_groups
from app.strategies.strategies import s1_dual_momentum

logger = logging.getLogger(__name__)


def _pool_symbols(session: Session) -> list[str]:
    rows = session.execute(select(EtfPool).where(EtfPool.enabled == True)).scalars().all()  # noqa: E712
    return [r.symbol for r in rows] or [p["symbol"] for p in DEFAULT_POOL]


def compute_signals(session: Session, broadcast=None) -> dict:
    groups = load_groups(session)
    symbols = _pool_symbols(session)
    panel = {}
    for symbol in symbols:
        df = read_daily(symbol)
        if not df.empty:
            panel[symbol] = df.copy()
    if not panel:
        return {"signals": 0, "note": "no data"}
    closes = pd.DataFrame({s: d.set_index("date")["close"] for s, d in panel.items()}).sort_index()
    market = closes.get("510300")
    if market is None:
        market = closes.iloc[:, 0]
    params = groups["strategy"]
    targets = s1_dual_momentum(closes, market, params)
    last_date = closes.index[-1]
    desired = [s for s in closes.columns if targets.loc[last_date, s] == 1]

    engine = PaperEngine(session)
    held = {p.symbol: p for p in session.execute(select(PaperPosition)).scalars() if p.qty > 0}
    risk = RiskEngine(session)
    generated = []

    # Stop-loss sells first.
    for t in risk.stop_loss_triggered():
        if held.get(t["symbol"]):
            generated.append(_upsert_signal(session, last_date, t["symbol"], "sell", 0.0,
                                            f"stop-loss {t['stop_loss_price']}", broadcast))

    # Circuit breaker: exit everything, block new buys.
    breaker = risk.circuit_breaker_triggered()
    if breaker:
        for sym in held:
            generated.append(_upsert_signal(session, last_date, sym, "sell", 0.0,
                                            "circuit breaker exit", broadcast))
        notify(session, "熔断触发", f"账户回撤超过 {risk.circuit_breaker_pct:.0%}，暂停开仓并发出卖出信号", "critical")

    # Strategy sells (held but no longer targeted).
    for sym in held:
        if sym not in desired and not breaker:
            generated.append(_upsert_signal(session, last_date, sym, "sell", 0.0,
                                            f"exited top-{params.get('buffer_rank', 3)} rank", broadcast))

    # Strategy buys (targeted but not held), subject to holding cap.
    if not breaker:
        slots_left = int(params.get("max_holdings", 2)) - len(held)
        for sym in desired:
            if sym in held:
                continue
            if slots_left <= 0:
                break
            df = panel[sym]
            price = float(df.iloc[-1]["close"])
            allowed, note = risk.position_check(sym, int(params.get("lot_size", 100)), price)
            if not allowed:
                notify(session, f"开仓被风控拦截：{sym}", note, "warning")
                continue
            slots_left -= 1
            generated.append(_upsert_signal(session, last_date, sym, "buy", 1.0,
                                            f"dual-momentum top rank (mf{params.get('momentum_fast')})", broadcast))

    return {"signals": len(generated), "date": str(last_date.date())}


def _upsert_signal(session: Session, trade_date, symbol: str, action: str, score: float,
                   reason: str, broadcast=None) -> Signal:
    td = trade_date.date() if isinstance(trade_date, pd.Timestamp) else trade_date
    existing = session.execute(
        select(Signal).where(
            Signal.trade_date == td,
            Signal.symbol == symbol,
            Signal.action == action,
            Signal.status == "pending",
        )
    ).scalar_one_or_none()
    if existing:
        existing.reason = reason
        session.commit()
        return existing
    pool = session.execute(select(EtfPool).where(EtfPool.symbol == symbol)).scalar_one_or_none()
    sig = Signal(
        trade_date=td,
        symbol=symbol,
        symbol_name=pool.name if pool else symbol,
        action=action,
        score=score,
        reason=reason,
        status="pending",
    )
    session.add(sig)
    session.commit()
    if broadcast:
        broadcast("signal_new", {
            "id": sig.id, "symbol": symbol, "action": action, "reason": reason, "status": "pending",
        })
    return sig
