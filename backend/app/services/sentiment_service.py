"""Sentiment query service."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import SentimentScore


def get_series(session: Session, symbol: str = "ALL", days: int = 30) -> list[dict]:
    rows = session.execute(
        select(SentimentScore)
        .where(SentimentScore.symbol == symbol)
        .order_by(SentimentScore.score_date.desc())
        .limit(days)
    ).scalars().all()
    rows = list(reversed(rows))
    return [
        {
            "date": str(r.score_date),
            "score": r.score,
            "pos": r.pos,
            "neu": r.neu,
            "neg": r.neg,
            "news_count": r.news_count,
        }
        for r in rows
    ]


def get_words(session: Session, limit: int = 30) -> list[dict]:
    """Top lexicon words from recent news (best-effort simple counting)."""
    from datetime import datetime, timedelta

    from app.data.resources.sentiment_lexicon import NEGATIVE_WORDS, POSITIVE_WORDS
    from app.models import NewsArticle

    since = datetime.now() - timedelta(days=7)
    rows = session.execute(
        select(NewsArticle.title, NewsArticle.content).where(NewsArticle.published_at >= since).limit(500)
    ).all()
    counts: dict[str, int] = {}
    for title, content in rows:
        text = f"{title} {content}".lower()
        for w in POSITIVE_WORDS | NEGATIVE_WORDS:
            if w in text:
                counts[w] = counts.get(w, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: kv[1], reverse=True)[:limit]
    return [{"word": w, "value": c} for w, c in ranked]
