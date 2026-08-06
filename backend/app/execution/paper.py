"""Paper-trading engine: confirm -> next-open fill -> position/nav updates."""

from __future__ import annotations

import logging
from datetime import date, datetime

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data.store import read_daily
from app.models import Order, PaperAccount, PaperNavHistory, PaperPosition, Signal
from app.services.notification_service import notify
from app.services.param_service import load_groups
from app.strategies.backtest import PRICE_LIMIT
from app.strategies.metrics import compute_metrics

logger = logging.getLogger(__name__)


def _fee(amount: float, groups: dict, scenario: str) -> float:
    rate = float(groups["strategy"].get("commission_rate", 0.00005))
    min_fee = float(groups["strategy"].get("min_commission", 5.0))
    fee = amount * rate
    if scenario == "conservative":
        fee = max(fee, min_fee)
    return round(fee, 2)


def _trades_with_pnl(orders: list[Order]) -> list[dict]:
    """Rebuild trade rows with running-average-cost PnL (paper convention)."""
    pos_qty: dict[str, int] = {}
    pos_cost: dict[str, float] = {}
    trades: list[dict] = []
    for o in orders:
        value = round(o.price * o.qty, 2)
        if o.side == "buy":
            qty = pos_qty.get(o.symbol, 0)
            cost = pos_cost.get(o.symbol, 0.0)
            new_qty = qty + o.qty
            pos_cost[o.symbol] = (cost * qty + o.price * o.qty + o.fee) / new_qty if new_qty else 0.0
            pos_qty[o.symbol] = new_qty
            pnl = 0.0
        else:
            pnl = round((o.price - pos_cost.get(o.symbol, 0.0)) * o.qty - o.fee, 2)
            pos_qty[o.symbol] = pos_qty.get(o.symbol, 0) - o.qty
        trades.append(
            {
                "side": o.side,
                "symbol": o.symbol,
                "value": value,
                "fee": o.fee,
                "pnl": pnl,
            }
        )
    return trades


class PaperEngine:
    def __init__(self, session: Session):
        self.session = session
        self.groups = load_groups(session)

    def ensure_account(self) -> PaperAccount:
        acc = self.session.execute(select(PaperAccount).order_by(PaperAccount.id)).scalars().first()
        if acc is None:
            acc = PaperAccount(initial_capital=1000.0, cash=1000.0, equity=1000.0, nav=1.0)
            self.session.add(acc)
            self.session.commit()
        return acc

    def reset(self, initial_capital: float | None = None) -> PaperAccount:
        """Reset the paper account to initial capital and clear positions/history."""
        acc = self.ensure_account()
        if initial_capital is not None:
            acc.initial_capital = round(float(initial_capital), 2)
        acc.cash = acc.initial_capital
        acc.equity = acc.initial_capital
        acc.nav = 1.0
        for pos in self.session.execute(select(PaperPosition)).scalars():
            self.session.delete(pos)
        for row in self.session.execute(select(PaperNavHistory)).scalars():
            self.session.delete(row)
        for order in self.session.execute(select(Order)).scalars():
            self.session.delete(order)
        self.session.commit()
        return acc

    def _next_open(self, symbol: str, after: date) -> tuple[str | None, float | None]:
        df = read_daily(symbol)
        if df.empty:
            return None, None
        df = df[df["date"] > pd.Timestamp(after)]
        if df.empty:
            return None, None
        first = df.iloc[0]
        prev_close = None
        before = df[df["date"] <= pd.Timestamp(after)]
        if not before.empty:
            prev_close = float(before.iloc[-1]["close"])
        open_price = float(first["open"])
        limit = PRICE_LIMIT.get(symbol)
        if prev_close and limit is not None and abs(open_price / prev_close - 1.0) >= limit:
            return None, None  # limit move blocks fill
        return str(first["date"].date()), open_price

    def fill_pending(self) -> dict:
        """Fill confirmed signals at the next available open after their trade date."""
        results: dict = {}
        acc = self.ensure_account()
        scenario = self.groups["strategy"].get("fee_scenario", "optimistic")
        slippage = float(self.groups["strategy"].get("slippage", 0.001))
        lot = int(self.groups["strategy"].get("lot_size", 100))
        signals = list(
            self.session.execute(
                select(Signal).where(Signal.status == "confirmed").order_by(Signal.id)
            ).scalars()
        )
        for sig in signals:
            already = self.session.execute(
                select(Order).where(Order.signal_id == sig.id, Order.status == "filled")
            ).first()
            if already:
                continue
            fill_date, open_price = self._next_open(sig.symbol, sig.trade_date)
            if fill_date is None or open_price is None:
                results[sig.id] = {"status": "pending", "reason": "no tradable next bar"}
                continue
            if sig.action == "buy":
                fill = open_price * (1.0 + slippage)
                qty = int(acc.cash / fill // lot) * lot
                if qty <= 0:
                    results[sig.id] = {"status": "rejected", "reason": "insufficient cash for one lot"}
                    continue
                # Enforce per-position cap at fill time (risk engine).
                self.session.flush()
                max_pos_pct = float(self.groups["risk"].get("max_position_pct", 0.60))
                other_value = sum(
                    p.qty * p.market_price
                    for p in self.session.execute(select(PaperPosition)).scalars()
                    if p.symbol != sig.symbol
                )
                equity_now = acc.cash + other_value
                max_qty = int(equity_now * max_pos_pct / fill // lot) * lot
                qty = min(qty, max_qty)
                if qty <= 0:
                    results[sig.id] = {"status": "rejected", "reason": "position cap blocks this lot"}
                    continue
                amount = fill * qty
                fee = _fee(amount, self.groups, scenario)
                if amount + fee > acc.cash:
                    qty = int((acc.cash - fee) / fill // lot) * lot
                    if qty <= 0:
                        results[sig.id] = {"status": "rejected", "reason": "insufficient cash"}
                        continue
                    amount = fill * qty
                    fee = _fee(amount, self.groups, scenario)
                acc.cash -= amount + fee
                pos = self.session.execute(
                    select(PaperPosition).where(PaperPosition.symbol == sig.symbol)
                ).scalar_one_or_none()
                if pos is None:
                    pos = PaperPosition(
                        symbol=sig.symbol, symbol_name=sig.symbol_name,
                        qty=0, avg_cost=0.0, market_price=0.0, stop_loss_price=0.0,
                    )
                    self.session.add(pos)
                total_cost = (pos.avg_cost or 0.0) * (pos.qty or 0) + amount + fee
                pos.qty += qty
                pos.avg_cost = total_cost / pos.qty if pos.qty else 0.0
                pos.stop_loss_price = round(pos.avg_cost * (1.0 - float(self.groups["risk"].get("stop_loss_pct", 0.08))), 4)
                results[sig.id] = {"status": "filled", "date": fill_date, "price": round(fill, 4), "qty": qty, "fee": fee}
            else:  # sell
                pos = self.session.execute(
                    select(PaperPosition).where(PaperPosition.symbol == sig.symbol)
                ).scalar_one_or_none()
                qty = pos.qty if pos else 0
                if qty <= 0:
                    results[sig.id] = {"status": "rejected", "reason": "no position"}
                    continue
                fill = open_price * (1.0 - slippage)
                amount = fill * qty
                fee = _fee(amount, self.groups, scenario)
                acc.cash += amount - fee
                pos.qty = 0
                pos.avg_cost = 0.0
                pos.stop_loss_price = 0.0
                results[sig.id] = {"status": "filled", "date": fill_date, "price": round(fill, 4), "qty": qty, "fee": fee}
            order = Order(
                signal_id=sig.id,
                symbol=sig.symbol,
                side=sig.action,
                price=round(open_price, 4),
                qty=results[sig.id]["qty"],
                fee=results[sig.id]["fee"],
                status="filled",
                filled_at=datetime.utcnow(),
            )
            self.session.add(order)
            sig.status = "filled"
            sig.updated_at = datetime.utcnow()
        self._refresh_valuations()
        self._record_nav()
        self.session.commit()
        return results

    def _refresh_valuations(self) -> None:
        """Mark positions to the latest close and update account equity."""
        self.session.flush()
        acc = self.ensure_account()
        market_value = 0.0
        for pos in self.session.execute(select(PaperPosition)).scalars():
            df = read_daily(pos.symbol)
            if not df.empty:
                pos.market_price = float(df.iloc[-1]["close"])
            market_value += pos.qty * pos.market_price
        acc.equity = round(acc.cash + market_value, 2)
        acc.nav = round(acc.equity / acc.initial_capital, 6)

    def _record_nav(self) -> None:
        self.session.flush()
        acc = self.ensure_account()
        today = date.today()
        row = self.session.execute(
            select(PaperNavHistory).where(PaperNavHistory.nav_date == today)
        ).scalar_one_or_none()
        if row is None:
            row = PaperNavHistory(nav_date=today)
            self.session.add(row)
        market_value = sum(p.qty * p.market_price for p in self.session.execute(select(PaperPosition)).scalars())
        row.cash = round(acc.cash, 2)
        row.market_value = round(market_value, 2)
        row.equity = round(acc.cash + market_value, 2)
        row.nav = round(row.equity / acc.initial_capital, 6)

    def positions(self) -> list[dict]:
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
            for p in self.session.execute(select(PaperPosition)).scalars()
            if p.qty > 0
        ]

    def equity_curve(self) -> list[dict]:
        rows = list(
            self.session.execute(
                select(PaperNavHistory).order_by(PaperNavHistory.nav_date)
            ).scalars()
        )
        return [
            {"date": str(r.nav_date), "equity": r.equity, "cash": r.cash, "nav": r.nav}
            for r in rows
        ]

    def performance(self) -> dict:
        """Net performance metrics from the NAV history (reuses compute_metrics)."""
        rows = list(
            self.session.execute(
                select(PaperNavHistory).order_by(PaperNavHistory.nav_date)
            ).scalars()
        )
        if not rows:
            return {}
        equity = pd.Series(
            [r.equity for r in rows],
            index=pd.DatetimeIndex([r.nav_date for r in rows]),
        )
        orders = list(
            self.session.execute(
                select(Order).order_by(Order.created_at, Order.id)
            ).scalars()
        )
        trades = _trades_with_pnl(orders)
        years = max((rows[-1].nav_date - rows[0].nav_date).days / 365.25, 1e-9)
        return compute_metrics(equity, trades, years)

    def confirm(self, signal: Signal, decision: str) -> dict:
        if decision == "confirm":
            signal.status = "confirmed"
            signal.confirmed_at = datetime.utcnow()
            self.session.commit()
            notify(self.session, f"信号已确认：{signal.symbol_name} {signal.action}",
                   f"{signal.trade_date} {signal.symbol} {signal.action}，等待次日开盘撮合", "info")
            return {"status": "confirmed", "id": signal.id}
        signal.status = "rejected"
        signal.confirmed_at = datetime.utcnow()
        self.session.commit()
        notify(self.session, f"信号已拒绝：{signal.symbol_name} {signal.action}", "", "info")
        return {"status": "rejected", "id": signal.id}
