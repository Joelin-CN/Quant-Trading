"""P0 composite sentiment index: news lexicon 40% + market structure 40% + heat 20%."""

from __future__ import annotations

import logging
from datetime import date, datetime

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_session_factory
from app.core.defaults import ETF_KEYWORDS
from app.data import news_classifier
from app.data.resources.sentiment_lexicon import score_text
from app.models import NewsArticle, Param, SentimentScore

logger = logging.getLogger(__name__)


def _bounded(value: float, lo: float = 0.0, hi: float = 100.0) -> float:
    return max(lo, min(hi, value))


def tag_news_symbol(text: str) -> str | None:
    """Tag a news text to a pool ETF by explicit code or pool keywords."""
    lowered = text.lower()
    for symbol, keywords in ETF_KEYWORDS.items():
        if symbol in text:
            return symbol
    for symbol, keywords in ETF_KEYWORDS.items():
        for kw in keywords:
            if kw.lower() in lowered:
                return symbol
    return None


def backfill_news_symbols(session: Session) -> int:
    """Tag news rows that have no symbol yet (idempotent).

    Pass 1: ETF keyword matching. Pass 2 (P1): DeepSeek attribution for rows
    that keywords cannot resolve (only when DEEPSEEK_API_KEY is configured).
    """
    updated = 0
    rows = session.execute(
        select(NewsArticle).where(NewsArticle.symbol.is_(None)).limit(2000)
    ).scalars().all()
    unattributed: list[dict] = []
    for row in rows:
        tag = tag_news_symbol(f"{row.title} {row.content}")
        if tag:
            row.symbol = tag
            updated += 1
        else:
            unattributed.append(
                {
                    "content_hash": row.content_hash,
                    "text": f"{row.title} {row.content}"[:300],
                }
            )
    if unattributed and get_settings().deepseek_api_key:
        mapping = news_classifier.classify_symbols(unattributed)
        for row in rows:
            if row.symbol is None:
                symbol = mapping.get(row.content_hash)
                if symbol:
                    row.symbol = symbol
                    updated += 1
    if updated:
        session.commit()
    return updated


def news_score_frame(session: Session, days: int = 30, symbol: str | None = None) -> pd.DataFrame:
    """Aggregate daily news lexicon scores from news_articles (optionally per ETF)."""
    since = datetime.now() - pd.Timedelta(days=days)
    query = select(NewsArticle.published_at, NewsArticle.title, NewsArticle.content).where(
        NewsArticle.published_at >= since
    )
    if symbol:
        query = query.where(NewsArticle.symbol == symbol)
    rows = session.execute(query).all()
    records = []
    for published, title, content in rows:
        day = published.date() if published else None
        if day is None:
            continue
        pos, neg = score_text(f"{title} {content}")
        records.append({"date": day, "pos": pos, "neg": neg, "n": 1})
    if not records:
        return pd.DataFrame(columns=["date", "pos", "neg", "n", "score"])
    df = pd.DataFrame(records)
    df["date"] = pd.to_datetime(df["date"])
    agg = df.groupby("date").agg(pos=("pos", "sum"), neg=("neg", "sum"), n=("n", "sum")).reset_index()
    total_hits = agg["pos"] + agg["neg"]
    agg["score"] = 100 * (agg["pos"] + 0.5 * agg["neg"]) / total_hits.replace(0, 1)
    agg["score"] = agg["score"].where(total_hits > 0, 50.0)
    return agg


def _symbol_news_texts(session: Session, symbol: str, days: int = 1, limit: int = 50) -> list[str]:
    since = datetime.now() - pd.Timedelta(days=days)
    rows = session.execute(
        select(NewsArticle.title, NewsArticle.content).where(
            NewsArticle.published_at >= since, NewsArticle.symbol == symbol
        ).limit(limit)
    ).all()
    return [f"{title} {content}" for title, content in rows]


def compute_sentiment_snapshot(session: Session, structure: dict | None = None) -> dict:
    """Compute today's composite sentiment for ALL / per-ETF / POOL and persist."""
    structure = structure or {}
    today = date.today()
    settings = get_settings()
    backfill_news_symbols(session)

    structure_score = _structure_score(structure)
    heat_score = _heat_score(structure)
    weights = _weights(session)

    def _snapshot_for(symbol: str | None) -> dict:
        news = news_score_frame(session, days=1, symbol=symbol)
        if not news.empty:
            news_score = float(news["score"].iloc[-1])
            news_count = int(news["n"].iloc[-1])
            pos_ratio = float(news["pos"].sum() / max(1, news["pos"].sum() + news["neg"].sum()))
            neg_ratio = 1.0 - pos_ratio
        else:
            news_score, news_count, pos_ratio, neg_ratio = 50.0, 0, 0.0, 0.0
        neu_ratio = max(0.0, 1.0 - pos_ratio - neg_ratio)
        # P1: LLM three-way sentiment override for a specific ETF's own news.
        if symbol and get_settings().deepseek_api_key:
            texts = _symbol_news_texts(session, symbol)
            llm_items = news_classifier.classify_sentiment(symbol, texts)
            if llm_items:
                counts = {"positive": 0, "neutral": 0, "negative": 0}
                for item in llm_items:
                    counts[item["sentiment"]] += 1
                n = sum(counts.values())
                if n:
                    news_count = n
                    pos_ratio = counts["positive"] / n
                    neu_ratio = counts["neutral"] / n
                    neg_ratio = counts["negative"] / n
                    news_score = 100 * (counts["positive"] + 0.5 * counts["neutral"]) / n
        composite = (
            news_score * weights["news"]
            + structure_score * weights["structure"]
            + heat_score * weights["heat"]
        )
        row = session.execute(
            select(SentimentScore).where(
                SentimentScore.symbol == (symbol or "ALL"), SentimentScore.score_date == today
            )
        ).scalar_one_or_none()
        if row is None:
            row = SentimentScore(symbol=symbol or "ALL", score_date=today)
            session.add(row)
        row.score = round(composite, 2)
        row.pos = round(pos_ratio, 4)
        row.neu = round(neu_ratio, 4)
        row.neg = round(neg_ratio, 4)
        row.news_count = news_count
        row.news_score = round(news_score, 2)
        row.structure_score = round(structure_score, 2)
        row.heat_score = round(heat_score, 2)
        return {
            "score": round(composite, 2),
            "pos": round(pos_ratio, 4),
            "neu": round(neu_ratio, 4),
            "neg": round(neg_ratio, 4),
            "news_count": news_count,
            "news_score": round(news_score, 2),
        }

    all_snap = _snapshot_for(None)
    per_symbol: dict[str, dict] = {}
    for symbol in ETF_KEYWORDS:
        per_symbol[symbol] = _snapshot_for(symbol)
    # POOL aggregate: simple average of per-ETF composites (neutral when no news).
    pool_score = sum(v["score"] for v in per_symbol.values()) / len(per_symbol)
    pool_row = session.execute(
        select(SentimentScore).where(
            SentimentScore.symbol == "POOL", SentimentScore.score_date == today
        )
    ).scalar_one_or_none()
    if pool_row is None:
        pool_row = SentimentScore(symbol="POOL", score_date=today)
        session.add(pool_row)
    pool_row.score = round(pool_score, 2)
    pool_row.news_count = sum(v["news_count"] for v in per_symbol.values())
    session.commit()

    logger.info(
        "sentiment snapshot %s: composite=%.1f news=%.1f structure=%.1f heat=%.1f",
        today, all_snap["score"], all_snap["news_score"], structure_score, heat_score,
    )
    return {
        "date": today.isoformat(),
        **all_snap,
        "structure_score": round(structure_score, 2),
        "heat_score": round(heat_score, 2),
        "pool_score": round(pool_score, 2),
        "per_symbol": per_symbol,
    }


def _weights(session: Session) -> dict:
    params: dict[str, float] = {}
    for row in session.execute(select(Param).where(Param.group == "sentiment")).scalars():
        params[row.key] = float(row.value)
    total = params.get("news_weight", 0.4) + params.get("structure_weight", 0.4) + params.get("heat_weight", 0.2)
    return {
        "news": params.get("news_weight", 0.4) / total,
        "structure": params.get("structure_weight", 0.4) / total,
        "heat": params.get("heat_weight", 0.2) / total,
    }


def _structure_score(structure: dict) -> float:
    """Market-structure proxy in 0-100 (higher = more bullish)."""
    scores: list[float] = []
    zt = structure.get("zt_pool") or {}
    dt = structure.get("dt_pool") or {}
    zt_n = zt.get("rows", 0) if isinstance(zt, dict) else 0
    dt_n = dt.get("rows", 0) if isinstance(dt, dict) else 0
    if zt_n + dt_n > 0:
        scores.append(100 * zt_n / (zt_n + dt_n))
    activity = structure.get("activity") or {}
    if isinstance(activity, dict):
        adv = int(activity.get("advance", 0) or 0)
        dec = int(activity.get("decline", 0) or 0)
        if adv + dec > 0:
            scores.append(100 * adv / (adv + dec))
    hsgt = structure.get("hsgt") or {}
    if isinstance(hsgt, dict):
        if hsgt.get("net_flow", 0) != 0:
            scores.append(65.0 if hsgt["net_flow"] > 0 else 35.0)
        adv = int(hsgt.get("advance", 0) or 0)
        dec = int(hsgt.get("decline", 0) or 0)
        if adv + dec > 0:
            scores.append(100 * adv / (adv + dec))
    if not scores:
        return 50.0
    return _bounded(float(sum(scores) / len(scores)))


def _heat_score(structure: dict) -> float:
    hot = structure.get("hot_rank") or {}
    if isinstance(hot, dict) and hot.get("rows"):
        return 55.0
    return 50.0
