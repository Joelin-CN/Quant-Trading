"""End-to-end demo: collect -> sentiment -> signals -> confirm -> fill -> report.

Usage (from backend/):
    python scripts/run_e2e_demo.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy import select  # noqa: E402

from app.core.defaults import DEFAULT_POOL  # noqa: E402
from app.core.db import get_session_factory  # noqa: E402
from app.data.collector import collect_daily, collect_market_structure, collect_news  # noqa: E402
from app.data.sentiment import compute_sentiment_snapshot  # noqa: E402
from app.execution.paper import PaperEngine  # noqa: E402
from app.models import Signal  # noqa: E402
from app.risk.engine import RiskEngine  # noqa: E402
from app.services.signal_service import compute_signals  # noqa: E402
from app.models import Order, PaperAccount, PaperNavHistory, PaperPosition  # noqa: E402


def main() -> None:
    session = get_session_factory()()
    try:
        # Reset paper-trading state so the demo is reproducible.
        for model in (Order, Signal, PaperNavHistory, PaperPosition, PaperAccount):
            session.query(model).delete()
        session.commit()
    finally:
        session.close()

    symbols = [p["symbol"] for p in DEFAULT_POOL]
    print("=== 1. Collect daily data ===")
    daily = collect_daily(symbols)
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if kk != "head" and kk != "tail"} for k, v in daily.items()}, ensure_ascii=False)[:800])

    print("\n=== 2. Collect news + market structure + sentiment ===")
    collect_news(symbols)
    structure = collect_market_structure()
    session = get_session_factory()()
    try:
        snap = compute_sentiment_snapshot(session, structure)
        print("sentiment:", json.dumps(snap, ensure_ascii=False))

        print("\n=== 3. Generate signals ===")
        result = compute_signals(session)
        print("signal result:", result)
        signals = list(session.execute(select(Signal).order_by(Signal.id.desc()).limit(10)).scalars())
        print("latest signals:", json.dumps(
            [{"id": s.id, "date": str(s.trade_date), "symbol": s.symbol, "action": s.action, "status": s.status, "reason": s.reason[:40]} for s in signals],
            ensure_ascii=False,
        ))

        print("\n=== 4. Confirm first pending buy signal (if any) ===")
        pending = [s for s in signals if s.status == "pending"]
        if not pending:
            # Market regime filter left no strategy signal; seed a clearly
            # labeled demo signal to exercise the confirm -> fill -> NAV path.
            import datetime as _dt

            from app.data.store import read_daily as _read_daily

            last_bar = _read_daily("512890")
            trade_date = last_bar["date"].iloc[-1] - _dt.timedelta(days=1) if not last_bar.empty else _dt.date.today()
            demo = Signal(
                trade_date=trade_date,
                symbol="512890",
                symbol_name="红利低波ETF",
                action="buy",
                score=1.0,
                reason="demo-only: exercise paper confirm/fill flow (market filter = cash)",
                status="pending",
            )
            session.add(demo)
            session.commit()
            pending = [demo]
            print("seeded demo signal (no strategy signal today)")
        if pending:
            target = next((s for s in pending if s.action == "buy"), pending[0])
            engine = PaperEngine(session)
            print("confirm:", engine.confirm(target, "confirm"))

            print("\n=== 5. Fill pending orders ===")
            fills = engine.fill_pending()
            print("fills:", json.dumps(fills, ensure_ascii=False, default=str)[:1000])
        else:
            print("no pending signals to confirm")

        print("\n=== 6. Paper account / positions / equity / risk ===")
        engine = PaperEngine(session)
        print("account:", json.dumps(
            {"initial_capital": engine.ensure_account().initial_capital, "cash": engine.ensure_account().cash,
             "equity": engine.ensure_account().equity, "nav": engine.ensure_account().nav},
            ensure_ascii=False,
        ))
        print("positions:", json.dumps(engine.positions(), ensure_ascii=False))
        orders = list(session.execute(select(Signal).limit(0)).scalars())
        print("equity_curve:", json.dumps(engine.equity_curve()[-5:], ensure_ascii=False))
        risk = RiskEngine(session)
        status = risk.status()
        print("risk_status:", json.dumps({k: v for k, v in status.items() if k != "positions"}, ensure_ascii=False))
        print("\nE2E DEMO COMPLETE")
    finally:
        session.close()


if __name__ == "__main__":
    main()
