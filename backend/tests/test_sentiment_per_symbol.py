"""Per-ETF sentiment snapshot tests."""

from datetime import datetime

from sqlalchemy import select

from app.data.sentiment import compute_sentiment_snapshot, tag_news_symbol
from app.models import NewsArticle, SentimentScore


def test_tag_news_symbol():
    assert tag_news_symbol("黄金价格大涨创历史新高") == "518880"
    assert tag_news_symbol("沪深300指数上涨") == "510300"
    assert tag_news_symbol("纳斯达克指数创新高") == "513100"
    assert tag_news_symbol("普通科技新闻") is None


def test_snapshot_writes_per_symbol_rows(db_session):
    db_session.query(NewsArticle).delete()
    db_session.add_all(
        [
            NewsArticle(
                source="em",
                title="黄金大涨创历史新高",
                content="避险需求推升黄金",
                content_hash="g1",
                published_at=datetime.now(),
            ),
            NewsArticle(
                source="em",
                title="沪深300成分股净利预增",
                content="蓝筹表现强势",
                content_hash="h1",
                published_at=datetime.now(),
            ),
            NewsArticle(
                source="em",
                title="某科技公司发布新品",
                content="与ETF无关",
                content_hash="t1",
                published_at=datetime.now(),
            ),
        ]
    )
    db_session.commit()

    snap = compute_sentiment_snapshot(db_session, {})
    rows = db_session.execute(select(SentimentScore)).scalars().all()
    symbols = {r.symbol for r in rows}
    assert "ALL" in symbols
    assert "POOL" in symbols
    assert "518880" in symbols
    assert "510300" in symbols

    gold = next(r for r in rows if r.symbol == "518880")
    hs300 = next(r for r in rows if r.symbol == "510300")
    assert gold.news_count > 0
    assert hs300.news_count > 0
    assert gold.score > 60  # positive-only news lifts the composite
    assert snap["per_symbol"]["518880"]["score"] == gold.score
    avg = sum(v["score"] for v in snap["per_symbol"].values()) / len(snap["per_symbol"])
    assert abs(snap["pool_score"] - avg) < 0.01
