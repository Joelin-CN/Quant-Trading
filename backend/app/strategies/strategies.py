"""Candidate ETF rotation strategies (S0-S3).

Each strategy maps daily close prices to a target-holdings DataFrame
(1 = hold at close of that day; executed at next day's open by the engine).
"""

from __future__ import annotations

import pandas as pd


def _rank_top(eligible: list[str], scores: pd.Series, top_n: int, buffer_rank: int, prev_holdings: list[str]) -> list[str]:
    """Pick top-N by score, keeping previous holdings that still rank inside the buffer.

    The union is re-ranked by score so a higher-scoring newcomer is never
    displaced by an older holding merely because it appears first in the
    previous-holdings list.
    """
    ranked = sorted(eligible, key=lambda c: scores[c], reverse=True)
    rank_index = {c: i for i, c in enumerate(ranked)}
    keep = {c for c in prev_holdings if c in rank_index and rank_index[c] < buffer_rank}
    candidates = set(ranked[:top_n]) | keep
    return sorted(candidates, key=lambda c: scores[c], reverse=True)[:top_n]


def s0_dual_ma(closes: pd.DataFrame, params: dict) -> pd.DataFrame:
    """S0 baseline: fast/slow MA cross + momentum ranking, top N held."""
    fast = int(params.get("s0_fast", 10))
    slow = int(params.get("s0_slow", 30))
    top_n = int(params.get("top_n", 2))
    buffer_rank = int(params.get("buffer_rank", 3))
    ma_fast = closes.rolling(fast).mean()
    ma_slow = closes.rolling(slow).mean()
    spread = (ma_fast - ma_slow) / ma_slow
    eligible = spread > 0
    targets = pd.DataFrame(0, index=closes.index, columns=closes.columns)
    prev: list[str] = []
    for dt in closes.index:
        syms = [c for c in closes.columns if not pd.isna(spread.loc[dt, c]) and bool(eligible.loc[dt, c])]
        prev = _rank_top(syms, spread.loc[dt], top_n, buffer_rank, prev)
        for s in prev:
            targets.loc[dt, s] = 1
    return targets


def s1_dual_momentum(closes: pd.DataFrame, market: pd.Series, params: dict) -> pd.DataFrame:
    """S1 (main): dual momentum + trend filters + market regime gate."""
    fast = int(params.get("momentum_fast", 20))
    trend_ma = int(params.get("trend_ma", 20))
    trend_ma_long = int(params.get("trend_ma_long", 60))
    market_ma = int(params.get("market_trend_ma", 20))
    top_n = int(params.get("top_n", 2))
    buffer_rank = int(params.get("buffer_rank", 3))

    mom = closes / closes.shift(fast) - 1.0
    ma = closes.rolling(trend_ma).mean()
    ma_long = closes.rolling(trend_ma_long).mean()
    ok = (closes > ma) & (closes > ma_long)
    market_ok = market > market.rolling(market_ma).mean()
    targets = pd.DataFrame(0, index=closes.index, columns=closes.columns)
    prev: list[str] = []
    for dt in closes.index:
        if pd.isna(market_ok.loc[dt]) or not bool(market_ok.loc[dt]):
            prev = []
            continue
        syms = [
            c for c in closes.columns
            if not pd.isna(mom.loc[dt, c]) and not pd.isna(ok.loc[dt, c]) and bool(ok.loc[dt, c])
        ]
        prev = _rank_top(syms, mom.loc[dt], top_n, buffer_rank, prev)
        for s in prev:
            targets.loc[dt, s] = 1
    return targets


def s2_risk_adjusted_momentum(closes: pd.DataFrame, market: pd.Series, params: dict) -> pd.DataFrame:
    """S2 variant: momentum / volatility ranking with trend filters."""
    fast = int(params.get("momentum_fast", 20))
    vol_window = int(params.get("vol_window", 20))
    trend_ma = int(params.get("trend_ma", 20))
    market_ma = int(params.get("market_trend_ma", 20))
    top_n = int(params.get("top_n", 2))
    buffer_rank = int(params.get("buffer_rank", 3))

    ret = closes.pct_change()
    mom = closes / closes.shift(fast) - 1.0
    vol = ret.rolling(vol_window).std()
    score = mom / vol.replace(0, float("nan"))
    ma = closes.rolling(trend_ma).mean()
    ok = closes > ma
    market_ok = market > market.rolling(market_ma).mean()
    targets = pd.DataFrame(0, index=closes.index, columns=closes.columns)
    prev: list[str] = []
    for dt in closes.index:
        if pd.isna(market_ok.loc[dt]) or not bool(market_ok.loc[dt]):
            prev = []
            continue
        syms = [
            c for c in closes.columns
            if not pd.isna(score.loc[dt, c]) and not pd.isna(ok.loc[dt, c]) and bool(ok.loc[dt, c])
        ]
        prev = _rank_top(syms, score.loc[dt], top_n, buffer_rank, prev)
        for s in prev:
            targets.loc[dt, s] = 1
    return targets


def s3_multi_period_momentum(closes: pd.DataFrame, market: pd.Series, params: dict) -> pd.DataFrame:
    """S3 variant: 0.4 x 1-month + 0.6 x 3-month momentum with MA filter."""
    fast = int(params.get("momentum_fast", 20))
    slow = int(params.get("momentum_slow", 60))
    weight_fast = float(params.get("momentum_fast_weight", 0.4))
    trend_ma = int(params.get("trend_ma", 20))
    market_ma = int(params.get("market_trend_ma", 20))
    top_n = int(params.get("top_n", 2))
    buffer_rank = int(params.get("buffer_rank", 3))

    mom_fast = closes / closes.shift(fast) - 1.0
    mom_slow = closes / closes.shift(slow) - 1.0
    score = weight_fast * mom_fast + (1.0 - weight_fast) * mom_slow
    ma = closes.rolling(trend_ma).mean()
    ok = closes > ma
    market_ok = market > market.rolling(market_ma).mean()
    targets = pd.DataFrame(0, index=closes.index, columns=closes.columns)
    prev: list[str] = []
    for dt in closes.index:
        if pd.isna(market_ok.loc[dt]) or not bool(market_ok.loc[dt]):
            prev = []
            continue
        syms = [
            c for c in closes.columns
            if not pd.isna(score.loc[dt, c]) and not pd.isna(ok.loc[dt, c]) and bool(ok.loc[dt, c])
        ]
        prev = _rank_top(syms, score.loc[dt], top_n, buffer_rank, prev)
        for s in prev:
            targets.loc[dt, s] = 1
    return targets
