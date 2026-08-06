"""Parquet persistence for market data under <repo>/data/market."""

from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd

from app.core.config import get_settings

logger = logging.getLogger(__name__)

DAILY_COLUMNS = ["date", "open", "high", "low", "close", "volume", "amount"]
MINUTE_COLUMNS = ["datetime", "open", "high", "low", "close", "volume", "amount"]


def daily_path(symbol: str) -> Path:
    return get_settings().market_data_dir / "daily" / f"{symbol}.parquet"


def minute_path(symbol: str, period: str) -> Path:
    return get_settings().market_data_dir / "minute" / f"{symbol}_{period}m.parquet"


def ensure_dirs() -> None:
    for sub in ("daily", "minute", "exports", "backtest", "logs", "tmp"):
        (get_settings().market_data_dir.parent / sub).mkdir(parents=True, exist_ok=True)


def read_daily(symbol: str) -> pd.DataFrame:
    path = daily_path(symbol)
    if not path.exists():
        return pd.DataFrame(columns=DAILY_COLUMNS)
    df = pd.read_parquet(path)
    if "date" in df.columns:
        df["date"] = pd.to_datetime(df["date"])
    return df


def write_daily(symbol: str, df: pd.DataFrame) -> None:
    path = daily_path(symbol)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)


def read_minute(symbol: str, period: str) -> pd.DataFrame:
    path = minute_path(symbol, period)
    if not path.exists():
        return pd.DataFrame(columns=MINUTE_COLUMNS)
    df = pd.read_parquet(path)
    if "datetime" in df.columns:
        df["datetime"] = pd.to_datetime(df["datetime"])
    return df


def write_minute(symbol: str, period: str, df: pd.DataFrame) -> None:
    path = minute_path(symbol, period)
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(path, index=False)


def read_bars(symbol: str, period: str) -> pd.DataFrame:
    """Return a unified OHLCV frame with a 'datetime' column for any period."""
    if period in ("1d", "1w", "1M"):
        df = read_daily(symbol)
        if df.empty:
            return df
        df = df.rename(columns={"date": "datetime"})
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
        return df
    df = read_minute(symbol, period)
    return df

