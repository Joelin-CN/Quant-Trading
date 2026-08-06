"""API smoke / integration tests (SQLite test environment)."""

from datetime import date, timedelta

from app.execution.paper import PaperEngine
from app.models import Signal


def test_health(client):
    assert client.get("/health").json()["status"] == "ok"


def test_params_flow(client):
    resp = client.get("/params")
    assert resp.status_code == 200
    body = resp.json()
    assert "strategy" in body["groups"] and "risk" in body["groups"]
    version = body["version"]

    # Valid update
    groups = body["groups"]
    groups["risk"]["max_position_pct"] = 0.5
    resp = client.put("/params", json={"version": version, "groups": groups})
    assert resp.status_code == 200
    assert resp.json()["groups"]["risk"]["max_position_pct"] == 0.5
    assert resp.json()["version"] > version

    # Invalid update
    bad = {"risk": {"max_position_pct": 2.5}}
    resp = client.put("/params", json={"groups": bad})
    assert resp.status_code == 422

    # Reset
    resp = client.post("/params/reset")
    assert resp.status_code == 200
    assert resp.json()["groups"]["risk"]["max_position_pct"] == 0.6


def test_params_max_holdings_cross_group_consistency(client):
    resp = client.get("/params")
    groups = resp.json()["groups"]
    groups["strategy"]["max_holdings"] = 3
    groups["risk"]["max_holdings"] = 2
    resp = client.put("/params", json={"groups": groups})
    assert resp.status_code == 422


def test_signal_confirm_and_paper_flow(client, db_session):
    sig = Signal(
        trade_date=date.today() - timedelta(days=1),
        symbol="510300",
        symbol_name="沪深300ETF",
        action="buy",
        score=1.0,
        reason="test",
        status="pending",
    )
    db_session.add(sig)
    db_session.commit()

    resp = client.get("/signals?status=pending")
    assert resp.status_code == 200
    signals = resp.json()
    assert any(s["symbol"] == "510300" and s["status"] == "pending" for s in signals)

    resp = client.post(f"/signals/{sig.id}/confirm", json={"decision": "confirm"})
    assert resp.status_code == 200
    assert resp.json()["status"] == "confirmed"

    resp = client.post(f"/signals/{sig.id}/confirm", json={"decision": "confirm"})
    assert resp.status_code == 409

    # Reject path
    sig2 = Signal(
        trade_date=date.today() - timedelta(days=1),
        symbol="510500",
        symbol_name="中证500ETF",
        action="sell",
        score=0.0,
        reason="test",
        status="pending",
    )
    db_session.add(sig2)
    db_session.commit()
    resp = client.post(f"/signals/{sig2.id}/confirm", json={"decision": "reject"})
    assert resp.json()["status"] == "rejected"

    # Paper endpoints respond (empty / seeded)
    assert client.get("/paper/positions").status_code == 200
    assert client.get("/paper/orders").status_code == 200
    assert client.get("/paper/equity").status_code == 200
    assert client.get("/paper/account").status_code == 200
    assert client.get("/risk/status").status_code == 200
    assert client.get("/notifications").status_code == 200


def test_backtest_flow(client):
    resp = client.post("/backtest/run", json={})
    assert resp.status_code == 200
    run_id = resp.json()["run_id"]
    resp = client.get(f"/backtest/results/{run_id}")
    assert resp.status_code == 200
    body = resp.json()
    assert "metrics" in body
    assert body["status"] == "done"


def test_market_and_sentiment_endpoints(client):
    assert client.get("/market/bars", params={"symbol": "510300", "period": "1d"}).status_code == 200
    assert client.get("/market/quote", params={"symbol": "510300"}).status_code == 200
    assert client.get("/sentiment", params={"symbol": "ALL", "days": 7}).status_code == 200
    assert client.get("/sentiment/words").status_code == 200
