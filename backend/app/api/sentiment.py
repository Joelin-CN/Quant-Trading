"""Sentiment routes."""

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.schemas.sentiment import SentimentResponse, SentimentWord
from app.services import keyword_service, sentiment_service

router = APIRouter(prefix="/sentiment", tags=["sentiment"])


@router.get("", response_model=SentimentResponse)
def series(symbol: str = "ALL", days: int = 30, db: Session = Depends(get_db)):
    points = sentiment_service.get_series(db, symbol, min(days, 365))
    return {"symbol": symbol, "points": points}


@router.get("/words", response_model=list[SentimentWord])
def words(limit: int = 30, symbol: str = "ALL", db: Session = Depends(get_db), response: Response = None):  # noqa: B008
    items = keyword_service.get_keywords(db, limit, symbol)
    response.headers["X-Keyword-Method"] = keyword_service.current_method(db)
    return items
