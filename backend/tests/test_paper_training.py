"""Paper-trading training features: account reset, initial capital, performance."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.models import AuditLog, Order, PaperNavHistory, PaperPosition


def _seed_account_state(db_session):
    from app.execution.paper import PaperEngine

    engine = PaperEngine(db_session)
    acc = engine.ensure_account()
    db_session.add(
        PaperPosition(
            symbol="510300",
            symbol_name="沪深300ETF",
            qty=100,
            avg_cost=4.0,
            market_price=4.1,
            stop_loss_price=3.68,
        )
    )
    db_session.add(
        PaperNavHistory(
            nav_date=datetime.now(UTC).date() - timedelta(days=1),
            cash=1000.0, market_value=0.0, equity=1000.0, nav=1.0,
        )
    )
    db_session.add(
        PaperNavHistory(
            nav_date=datetime.now(UTC).date(),
            cash=500.0, market_value=410.0, equity=910.0, nav=0.91,
        )
    )
    db_session.add(
        Order(symbol="510300", side="buy", price=4.0, qty=100, fee=5.0, status="filled")
    )
    db_session.commit()
    return acc


def test_paper_reset_clears_account(client, db_session):
    acc = _seed_account_state(db_session)
    assert acc.cash == 1000.0

    resp = client.post("/paper/reset")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["initial_capital"] == 1000.0
    assert body["cash"] == 1000.0
    assert body["equity"] == 1000.0
    assert body["nav"] == 1.0

    assert client.get("/paper/positions").json() == []
    assert db_session.execute(select(PaperNavHistory)).scalars().first() is None
    assert db_session.execute(select(Order)).scalars().first() is None
    logs = list(
        db_session.execute(
            select(AuditLog).where(AuditLog.user_action == "paper_account_reset")
        ).scalars()
    )
    assert any(log.detail.get("mode") == "paper" for log in logs)


def test_paper_reset_with_initial_capital(client, db_session):
    client.get("/paper/account")  # ensure account exists
    resp = client.post("/paper/reset", json={"initial_capital": 2000})
    assert resp.status_code == 200
    body = resp.json()
    assert body["initial_capital"] == 2000.0
    assert body["cash"] == 2000.0
    assert body["equity"] == 2000.0
    assert body["nav"] == 1.0

    resp = client.post("/paper/reset", json={"initial_capital": -5})
    assert resp.status_code == 422


def test_paper_performance_metrics(client, db_session):
    assert client.get("/paper/performance").json() == {}

    _seed_account_state(db_session)
    resp = client.get("/paper/performance")
    assert resp.status_code == 200
    metrics = resp.json()
    assert "total_return" in metrics
    assert "sharpe" in metrics
    assert "max_drawdown" in metrics
    assert "win_rate" in metrics
    assert "annual_turnover" in metrics
    assert "trade_count" in metrics and metrics["trade_count"] >= 1
