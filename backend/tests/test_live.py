"""Live-channel guard and placeholder-flow tests."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.models import AuditLog, LiveAccount, LiveOrder, LivePosition, Signal


def _clear_live(db_session) -> None:
    for model in (LiveOrder, LivePosition, LiveAccount):
        for row in db_session.execute(select(model)).scalars():
            db_session.delete(row)
    db_session.commit()


def _pending_signal(db_session, symbol: str = "510300") -> Signal:
    sig = Signal(
        trade_date=datetime.now(UTC).date() - timedelta(days=1),
        symbol=symbol,
        symbol_name="沪深300ETF",
        action="buy",
        score=1.0,
        reason="test",
        est_cost=500.0,
        status="pending",
    )
    db_session.add(sig)
    db_session.commit()
    return sig


def test_live_endpoints_blocked_when_disabled(client):
    assert client.get("/live/status").status_code == 403
    assert client.get("/live/account").status_code == 403
    assert client.get("/live/positions").status_code == 403
    assert client.get("/live/orders").status_code == 403
    assert client.get("/live/performance").status_code == 403
    assert client.get("/risk/status", params={"mode": "live"}).status_code == 403


def test_live_flow_placeholder(client, db_session, monkeypatch):
    from app.core.config import get_settings
    from app.services import live_service

    _clear_live(db_session)
    monkeypatch.setattr(get_settings(), "live_enabled", True)
    monkeypatch.setattr(
        live_service, "_now", lambda: datetime(2026, 8, 6, 10, 0, tzinfo=UTC)
    )

    assert client.get("/live/status").json() == {"enabled": True, "demo": True, "broker": "placeholder"}
    account = client.get("/live/account").json()
    assert account["initial_capital"] == 1000.0 and account["demo"] is True
    assert client.get("/live/positions").json() == []
    assert client.get("/live/orders").json() == []
    assert client.get("/live/performance").json() == {}
    assert client.get("/risk/status", params={"mode": "live"}).status_code == 200

    sig = _pending_signal(db_session)
    resp = client.post(f"/signals/{sig.id}/confirm", json={"decision": "confirm", "mode": "live"})
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["status"] == "confirmed" and payload["demo"] is True

    orders = list(db_session.execute(select(LiveOrder)).scalars())
    assert len(orders) == 1
    assert orders[0].signal_id == sig.id
    assert orders[0].status == "demo_pending"
    assert client.get("/live/orders").json()[0]["signal_id"] == sig.id
    logs = list(
        db_session.execute(
            select(AuditLog).where(AuditLog.user_action == "signal_confirm")
        ).scalars()
    )
    assert any(
        log.detail.get("mode") == "live" and log.detail.get("account") is not None
        for log in logs
    )


def test_live_confirm_blocked_outside_session(client, db_session, monkeypatch):
    from app.core.config import get_settings
    from app.services import live_service

    _clear_live(db_session)
    monkeypatch.setattr(get_settings(), "live_enabled", True)
    monkeypatch.setattr(
        live_service, "_now", lambda: datetime(2026, 8, 6, 16, 30, tzinfo=UTC)
    )
    sig = _pending_signal(db_session)
    resp = client.post(f"/signals/{sig.id}/confirm", json={"decision": "confirm", "mode": "live"})
    assert resp.status_code == 403
    assert "trading session" in resp.json()["detail"]
    logs = list(
        db_session.execute(
            select(AuditLog).where(AuditLog.user_action == "signal_confirm_blocked")
        ).scalars()
    )
    assert any(log.detail.get("reason") == "outside trading session" for log in logs)


def test_live_confirm_blocked_by_circuit_breaker(client, db_session, monkeypatch):
    from app.core.config import get_settings
    from app.services import live_service

    _clear_live(db_session)
    monkeypatch.setattr(get_settings(), "live_enabled", True)
    monkeypatch.setattr(
        live_service, "_now", lambda: datetime(2026, 8, 6, 10, 0, tzinfo=UTC)
    )
    db_session.add(
        LiveAccount(initial_capital=1000.0, cash=100.0, equity=100.0, nav=0.1)
    )
    db_session.commit()
    sig = _pending_signal(db_session)
    resp = client.post(f"/signals/{sig.id}/confirm", json={"decision": "confirm", "mode": "live"})
    assert resp.status_code == 403
    assert "circuit breaker" in resp.json()["detail"]
