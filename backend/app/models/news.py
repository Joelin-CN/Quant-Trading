"""News articles and aggregated sentiment scores."""

from datetime import date, datetime

from sqlalchemy import Date, DateTime, Float, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class NewsArticle(Base):
    __tablename__ = "news_articles"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    source: Mapped[str] = mapped_column(String(32), default="")
    title: Mapped[str] = mapped_column(String(512))
    content: Mapped[str] = mapped_column(Text, default="")
    content_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    url: Mapped[str] = mapped_column(String(512), default="")
    symbol: Mapped[str | None] = mapped_column(String(10), nullable=True, index=True)
    published_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class SentimentScore(Base):
    __tablename__ = "sentiment_scores"
    __table_args__ = (UniqueConstraint("symbol", "score_date", name="uq_sentiment_symbol_date"),)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    symbol: Mapped[str] = mapped_column(String(10), default="ALL", index=True)
    score_date: Mapped[date] = mapped_column(Date, index=True)
    score: Mapped[float] = mapped_column(Float, default=50.0)  # 0-100 composite
    pos: Mapped[float] = mapped_column(Float, default=0.0)
    neu: Mapped[float] = mapped_column(Float, default=0.0)
    neg: Mapped[float] = mapped_column(Float, default=0.0)
    news_count: Mapped[int] = mapped_column(Integer, default=0)
    news_score: Mapped[float] = mapped_column(Float, default=50.0)
    structure_score: Mapped[float] = mapped_column(Float, default=50.0)
    heat_score: Mapped[float] = mapped_column(Float, default=50.0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

