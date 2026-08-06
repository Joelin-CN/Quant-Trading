"""Cleaning / deduplication / completeness helpers."""

from __future__ import annotations

import pandas as pd


def clean_daily(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    out = df.copy()
    out["date"] = pd.to_datetime(out["date"], errors="coerce")
    out = out.dropna(subset=["date", "close"])
    out = out.drop_duplicates(subset=["date"], keep="last")
    out = out.sort_values("date").reset_index(drop=True)
    return out


def clean_minute(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return df
    out = df.copy()
    out["datetime"] = pd.to_datetime(out["datetime"], errors="coerce")
    out = out.dropna(subset=["datetime", "close"])
    out = out.drop_duplicates(subset=["datetime"], keep="last")
    out = out.sort_values("datetime").reset_index(drop=True)
    return out


def daily_gaps(df: pd.DataFrame) -> list[str]:
    """List of missing business days between first and last available dates."""
    if df.empty or len(df) < 2:
        return []
    index = pd.bdate_range(df["date"].min(), df["date"].max())
    present = set(df["date"].dt.normalize())
    return [d.strftime("%Y-%m-%d") for d in index if d not in present]


def apply_qfq(df: pd.DataFrame, dividends: pd.DataFrame) -> pd.DataFrame:
    """Forward-adjust (qfq) prices using per-share cash dividend schedule.

    Formula: for each ex-date E with dividend d and close C_E, all prices on
    dates before E are multiplied by (1 - d / C_E). Latest prices stay as-is.
    """
    if df.empty or dividends.empty:
        return df
    out = df.copy()
    div = dividends.copy()
    div["date"] = pd.to_datetime(div["date"], errors="coerce")
    div = div.dropna(subset=["date"]).sort_values("date")
    div["cum_dividend"] = pd.to_numeric(div["cum_dividend"], errors="coerce").fillna(0.0)
    div["event"] = div["cum_dividend"].diff().fillna(div["cum_dividend"])
    factor = 1.0
    for _, row in div.iloc[::-1].iterrows():
        ex_date = row["date"]
        event = float(row["event"])
        if event <= 0:
            continue
        close_on_ex = out.loc[out["date"] == ex_date, "close"]
        if close_on_ex.empty or float(close_on_ex.iloc[0]) <= 0:
            continue
        adj = 1.0 - event / float(close_on_ex.iloc[0])
        mask = out["date"] < ex_date
        out.loc[mask, ["open", "high", "low", "close"]] *= adj
    return out
