"""Market data service (parquet-backed)."""

from __future__ import annotations

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data import collector
from app.data.store import read_bars, read_daily
from app.models import EtfPool

PERIOD_MAP = {"1m": "1", "5m": "5", "15m": "15", "30m": "30", "60m": "60"}
_BEIJING_OFFSET = "+08:00"


def _fmt_datetime(value) -> str:
    """Serialize a naive Beijing-time value with an explicit +08:00 offset."""
    iso = value.isoformat()
    if value.tzinfo is not None:
        return iso
    return f"{iso}{_BEIJING_OFFSET}"


def get_bars(
    symbol: str,
    period: str,
    start: str | None = None,
    end: str | None = None,
    live: bool = False,
) -> dict:
    if period in PERIOD_MAP:
        store_period = PERIOD_MAP[period]
        if live:
            # Minute view: pull the latest bars from Sina and merge (60s cache).
            try:
                collector.refresh_minute_live(symbol, store_period)
            except Exception:
                pass  # serve last persisted snapshot if the live source is down
        df = read_bars(symbol, store_period)
    elif period in ("1d", "1w", "1M"):
        store_period = period
        df_daily = read_daily(symbol)
        if live:
            # Day/week/month view: append today's intraday bar aggregated from
            # minute data when the daily history does not include today yet.
            today_bar = _today_bar_from_minute(symbol)
            if today_bar is not None:
                df_daily = pd.concat([df_daily, today_bar], ignore_index=True)
                df_daily = df_daily.drop_duplicates(subset=["date"], keep="last").sort_values("date")
        df = df_daily.rename(columns={"date": "datetime"})
        if period == "1w":
            df = df.set_index("datetime").resample("W-FRI").agg(
                {"open": "first", "high": "max", "low": "min", "close": "last",
                 "volume": "sum", "amount": "sum"}
            ).dropna(subset=["close"]).reset_index()
        elif period == "1M":
            df = df.set_index("datetime").resample("ME").agg(
                {"open": "first", "high": "max", "low": "min", "close": "last",
                 "volume": "sum", "amount": "sum"}
            ).dropna(subset=["close"]).reset_index()
    else:
        raise ValueError(f"unsupported period: {period}")
    if df.empty:
        return {"symbol": symbol, "period": period, "bars": []}
    if start:
        df = df[df["datetime"].dt.date >= pd.to_datetime(start).date()]
    if end:
        df = df[df["datetime"].dt.date <= pd.to_datetime(end).date()]
    bars = [
        {
            "datetime": _fmt_datetime(row["datetime"]) if hasattr(row["datetime"], "isoformat") else str(row["datetime"]),
            "open": round(float(row["open"]), 4),
            "high": round(float(row["high"]), 4),
            "low": round(float(row["low"]), 4),
            "close": round(float(row["close"]), 4),
            "volume": float(row["volume"]),
        }
        for _, row in df.iterrows()
    ]
    return {"symbol": symbol, "period": period, "bars": bars}


def _today_bar_from_minute(symbol: str) -> pd.DataFrame | None:
    """Aggregate today's OHLCV from the symbol's 5-minute bars (1m fallback)."""
    minute = None
    for period in ("5", "1"):
        df = _read_minute_unchecked(symbol, period)
        if df is not None and not df.empty:
            minute = df
            break
    if minute is None or minute.empty:
        return None
    today = pd.Timestamp.today().normalize()
    sub = minute[minute["datetime"].dt.date == today.date()]
    if sub.empty:
        return None
    return pd.DataFrame(
        [
            {
                "date": today,
                "open": sub["open"].iloc[0],
                "high": sub["high"].max(),
                "low": sub["low"].min(),
                "close": sub["close"].iloc[-1],
                "volume": sub["volume"].sum(),
                "amount": sub["amount"].sum() if "amount" in sub.columns else 0.0,
            }
        ]
    )


def _read_minute_unchecked(symbol: str, period: str):
    from app.data.store import read_minute

    try:
        return read_minute(symbol, period)
    except Exception:
        return None


def get_quote(session: Session, symbol: str) -> dict:
    pool = session.execute(select(EtfPool).where(EtfPool.symbol == symbol)).scalar_one_or_none()
    name = pool.name if pool else symbol
    df = read_daily(symbol)
    if df.empty:
        return {"symbol": symbol, "name": name, "price": 0.0, "change_pct": 0.0, "volume": 0.0, "updated_at": ""}
    last = df.iloc[-1]
    prev = df.iloc[-2] if len(df) > 1 else last
    price = float(last["close"])
    change = (price / float(prev["close"]) - 1.0) if float(prev["close"]) > 0 else 0.0
    return {
        "symbol": symbol,
        "name": name,
        "price": round(price, 4),
        "change_pct": round(change * 100, 2),
        "volume": float(last.get("volume", 0) or 0),
        "updated_at": str(last["date"]),
    }
