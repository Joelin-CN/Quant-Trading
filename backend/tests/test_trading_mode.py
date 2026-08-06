"""Trading-mode API tests (SQLite test environment)."""

from datetime import UTC, datetime, timedelta

from sqlalchemy import select

from app.models import AuditLog, LiveAccount, LiveOrder, LivePosition, Signal


def _add_pending_signal(db_session, symbol: str = "510300") -> Signal:
    sig = Signal(
        trade_date=datetime.now(UTC).date() - timedelta(days=1),
        symbol=symbol,
        symbol_name="沪深300ETF",
        action="buy",
        score=1.0,
        reason="test",
        status="pending",
    )
    db_session.add(sig)
    db_session.commit()
    return sig


def test_trading_mode_default(client):
    resp = client.get("/trading/mode")
    assert resp.status_code == 200
    assert resp.json() == {"current": "paper", "available": ["paper"], "live_enabled": False}


def test_confirm_live_blocked_when_disabled(client, db_session):
    sig = _add_pending_signal(db_session)
    resp = client.post(f"/signals/{sig.id}/confirm", json={"decision": "confirm", "mode": "live"})
    assert resp.status_code == 403
    assert resp.json()["detail"] == "live trading is not enabled"

    logs = list(
        db_session.execute(
            select(AuditLog).where(AuditLog.user_action == "signal_confirm_blocked")
        ).scalars()
    )
    assert any(
        log.detail.get("mode") == "live" and log.detail.get("signal_id") == sig.id for log in logs
    )


def test_confirm_default_paper_audits_mode(client, db_session):
    sig = _add_pending_signal(db_session, symbol="510500")
    resp = client.post(f"/signals/{sig.id}/confirm", json={"decision": "confirm"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "confirmed"

    logs = list(
        db_session.execute(
            select(AuditLog).where(AuditLog.user_action == "signal_confirm")
        ).scalars()
    )
    assert any(
        log.detail.get("mode") == "paper" and log.detail.get("signal_id") == sig.id for log in logs
    )


def test_live_enabled_exposes_available_and_routes_placeholder(client, db_session, monkeypatch):
    from app.core.config import get_settings
    from app.services import live_service

    for model in (LiveOrder, LivePosition, LiveAccount):
        for row in db_session.execute(select(model)).scalars():
            db_session.delete(row)
    db_session.commit()
    settings = get_settings()
    monkeypatch.setattr(settings, "live_enabled", True)
    monkeypatch.setattr(
        live_service, "_now", lambda: datetime(2026, 8, 6, 10, 0, tzinfo=UTC)
    )

    resp = client.get("/trading/mode")
    assert resp.status_code == 200
    body = resp.json()
    assert body["live_enabled"] is True
    assert body["available"] == ["paper", "live"]

    sig = _add_pending_signal(db_session, symbol="159915")
    resp = client.post(f"/signals/{sig.id}/confirm", json={"decision": "confirm", "mode": "live"})
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["status"] == "confirmed"
    assert payload["mode"] == "live"
    assert payload["demo"] is True

    orders = list(db_session.execute(select(LiveOrder)).scalars())
    assert any(o.signal_id == sig.id for o in orders)
    logs = list(
        db_session.execute(
            select(AuditLog).where(AuditLog.user_action == "signal_confirm")
        ).scalars()
    )
    assert any(log.detail.get("mode") == "live" and log.detail.get("signal_id") == sig.id for log in logs)
