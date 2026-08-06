"""Market service unit tests (no network)."""

import pandas as pd

from app.services.market_service import _today_bar_from_minute


def test_today_bar_aggregation(monkeypatch):
    today = pd.Timestamp.today().normalize()
    df = pd.DataFrame(
        {
            "datetime": [today + pd.Timedelta(hours=9, minutes=35), today + pd.Timedelta(hours=9, minutes=40)],
            "open": [10.0, 10.2],
            "high": [10.3, 10.4],
            "low": [9.9, 10.1],
            "close": [10.2, 10.4],
            "volume": [100, 200],
            "amount": [1000.0, 2000.0],
        }
    )
    monkeypatch.setattr(
        "app.services.market_service._read_minute_unchecked", lambda symbol, period: df
    )
    out = _today_bar_from_minute("510300")
    assert out is not None
    row = out.iloc[0]
    assert row["open"] == 10.0
    assert row["close"] == 10.4
    assert row["high"] == 10.4
    assert row["low"] == 9.9
    assert row["volume"] == 300
    assert row["amount"] == 3000.0
