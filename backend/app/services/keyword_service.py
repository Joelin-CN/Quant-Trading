"""Keyword extraction: DeepSeek LLM (primary) with lexicon fallback.

The P0 lexicon approach returns noisy, redundant words (e.g. both 上涨 and
上涨-related synonyms). When DEEPSEEK_API_KEY is configured, recent news is
summarized into 8-15 concise keywords by the LLM; otherwise (or on failure) the
service degrades to the built-in Chinese financial lexicon.
"""

from __future__ import annotations

import json
import logging
import re
import time
from datetime import datetime, timedelta

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.data.resources.sentiment_lexicon import NEGATIVE_WORDS, POSITIVE_WORDS
from app.models import NewsArticle

logger = logging.getLogger(__name__)

SENTIMENTS = {"positive", "negative", "neutral"}
_CACHE: dict[str, tuple[float, str, list[dict]]] = {}
_CACHE_TTL = 600.0  # seconds
_last_method: str | None = None


def get_keywords(session: Session, limit: int = 30, symbol: str | None = None) -> list[dict]:
    """Return [{word, value, sentiment?}] using LLM when available, else lexicon.

    symbol: None/"ALL" -> global news; "POOL" -> all ETF-tagged news;
    a pool code (e.g. "518880") -> that ETF's own tagged news.
    """
    settings = get_settings()
    scope = symbol or "ALL"
    cache_key = f"{datetime.now().strftime('%Y-%m-%d')}:{limit}:{scope}"
    cached = _CACHE.get(cache_key)
    if cached and time.time() - cached[0] < _CACHE_TTL:
        return [dict(item) for item in cached[2]]

    if settings.deepseek_api_key:
        try:
            items = _extract_with_llm(session, limit, scope)
            if items:
                global _last_method
                _last_method = "llm"
                _CACHE[cache_key] = (time.time(), "llm", items)
                return [dict(item) for item in items]
            logger.warning("LLM keyword extraction returned empty; falling back to lexicon")
        except Exception as exc:  # noqa: BLE001 - degrade gracefully
            logger.warning("LLM keyword extraction failed (%s); falling back to lexicon", exc)
    items = _extract_with_lexicon(session, limit, scope)
    _last_method = "lexicon"
    _CACHE[cache_key] = (time.time(), "lexicon", items)
    return [dict(item) for item in items]


def current_method(session: Session) -> str:
    """Expose which extractor actually produced the current result."""
    if _last_method:
        return _last_method
    return get_settings().deepseek_api_key and "llm" or "lexicon"


def _recent_news(session: Session, days: int = 3, max_rows: int = 80, scope: str = "ALL") -> str:
    since = datetime.now() - timedelta(days=days)
    query = (
        select(NewsArticle.title, NewsArticle.content)
        .where(NewsArticle.published_at >= since)
        .order_by(NewsArticle.published_at.desc())
        .limit(max_rows)
    )
    if scope not in ("ALL", "POOL"):
        query = query.where(NewsArticle.symbol == scope)
    elif scope == "POOL":
        query = query.where(NewsArticle.symbol.is_not(None))
    rows = session.execute(query).all()
    lines = []
    for title, content in rows:
        line = f"{title or ''} {content or ''}".strip()
        lines.append(line[:160])
    return "\n".join(lines)[:8000]


def _extract_with_llm(session: Session, limit: int, scope: str = "ALL") -> list[dict]:
    settings = get_settings()
    news_text = _recent_news(session, scope=scope)
    if not news_text.strip():
        return []
    if scope in ("ALL", "POOL"):
        count_hint = f"最多 {limit} 个词"
    else:
        count_hint = "3-10 个词；如果新闻太少，按实际内容提取，宁缺毋滥"
    system_prompt = (
        f"你是一名中文金融新闻关键词提取器。下面是最近若干条财经新闻（标题+摘要）。"
        f"请提取最能概括这批新闻主题的关键词（{count_hint}），要求："
        "1) 简练、去冗余：把同义表达合并为一个词（如“上涨/攀升/走高/大涨”合并为“上涨”）；"
        "2) 聚焦主题，避免“风险”“市场”这类空泛词（除非确实是主题）；"
        "3) 每个词给出 0-100 的重要度 value 和情绪倾向 sentiment（positive/negative/neutral）。"
        f'只输出 JSON：{{"keywords":[{{"word":"...","value":80,"sentiment":"positive"}}]}}。'
    )
    payload = {
        "model": settings.deepseek_model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": news_text},
        ],
        "temperature": 0.3,
        "max_tokens": 2000,
        "stream": False,
        "thinking": {"type": "disabled"},
        "response_format": {"type": "json_object"},
    }
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {settings.deepseek_api_key}",
    }
    url = f"{settings.deepseek_base_url.rstrip('/')}/chat/completions"
    resp = httpx.post(url, json=payload, headers=headers, timeout=settings.deepseek_timeout)
    resp.raise_for_status()
    content = resp.json()["choices"][0]["message"]["content"]
    return _parse_llm_json(content, limit)


def _parse_llm_json(content: str, limit: int) -> list[dict]:
    """Robustly parse the LLM JSON response into normalized keyword items."""
    text = content.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.S)
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, flags=re.S)
        if not match:
            raise ValueError("no JSON object found in LLM response")
        data = json.loads(match.group(0))
    raw = data.get("keywords", []) if isinstance(data, dict) else data
    if not isinstance(raw, list):
        raise ValueError("LLM response is not a keyword list")
    items: list[dict] = []
    seen: set[str] = set()
    for row in raw[:limit]:
        word = str(row.get("word", "")).strip()
        if not word or word in seen:
            continue
        seen.add(word)
        try:
            value = max(0, min(100, int(float(row.get("value", 50)))))
        except (TypeError, ValueError):
            value = 50
        sentiment = str(row.get("sentiment", "neutral")).lower()
        if sentiment not in SENTIMENTS:
            sentiment = "neutral"
        items.append({"word": word[:20], "value": value, "sentiment": sentiment})
    return items


def _extract_with_lexicon(session: Session, limit: int, scope: str = "ALL") -> list[dict]:
    """Legacy P0 extractor: count lexicon substring hits over recent news."""
    since = datetime.now() - timedelta(days=7)
    query = (
        select(NewsArticle.title, NewsArticle.content)
        .where(NewsArticle.published_at >= since)
        .limit(500)
    )
    if scope not in ("ALL", "POOL"):
        query = query.where(NewsArticle.symbol == scope)
    elif scope == "POOL":
        query = query.where(NewsArticle.symbol.is_not(None))
    rows = session.execute(query).all()
    counts: dict[str, int] = {}
    for title, content in rows:
        text = f"{title} {content}".lower()
        for w in POSITIVE_WORDS | NEGATIVE_WORDS:
            if w in text:
                counts[w] = counts.get(w, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: kv[1], reverse=True)[:limit]
    return [
        {
            "word": w,
            "value": c,
            "sentiment": "positive" if w in POSITIVE_WORDS else "negative",
        }
        for w, c in ranked
    ]
