"""Sentiment schemas."""

from pydantic import BaseModel


class SentimentPoint(BaseModel):
    date: str
    score: float
    pos: float
    neu: float
    neg: float
    news_count: int


class SentimentResponse(BaseModel):
    symbol: str
    points: list[SentimentPoint]


class SentimentWord(BaseModel):
    word: str
    value: float
    sentiment: str | None = None
