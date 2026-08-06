"""DeepSeek-based news attribution and sentiment classification (P1).

Two tasks:
1. classify_symbols: assign unattributed global news to one of the 8 pool ETFs
   (or NONE) — more accurate than substring keywords.
2. classify_sentiment: three-way sentiment (positive/neutral/negative) for a
   specific ETF's own news — replaces the crude lexicon score when available.

Both degrade to keyword/lexicon fallbacks on missing key or upstream failure,
and are cached per day to avoid repeated LLM calls.
"""

from __future__ import annotations

import json
import logging
import re
import time

import httpx

from app.core.config import get_settings
from app.core.defaults import ETF_KEYWORDS

logger = logging.getLogger(__name__)

_ATTRIBUTION_CACHE: dict[str, tuple[float, dict[str, str | None]]] = {}
_SENTIMENT_CACHE: dict[str, tuple[float, list[dict]]] = {}
_CACHE_TTL = 600.0
_BATCH = 40


def _call_llm(system: str, user: str) -> str:
    settings = get_settings()
    if not settings.deepseek_api_key:
        raise RuntimeError("DEEPSEEK_API_KEY not configured")
    payload = {
        "model": settings.deepseek_model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0.1,
        "max_tokens": 2000,
        "stream": False,
        "thinking": {"type": "disabled"},
        "response_format": {"type": "json_object"},
    }
    url = f"{settings.deepseek_base_url.rstrip('/')}/chat/completions"
    resp = httpx.post(
        url,
        json=payload,
        headers={"Content-Type": "application/json", "Authorization": f"Bearer {settings.deepseek_api_key}"},
        timeout=settings.deepseek_timeout,
    )
    resp.raise_for_status()
    return resp.json()["choices"][0]["message"]["content"]


def _parse_json(text: str) -> dict:
    cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.S)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, flags=re.S)
        if not match:
            raise ValueError("no JSON object in LLM response")
        return json.loads(match.group(0))


def classify_symbols(items: list[dict]) -> dict[str, str | None]:
    """Classify [{content_hash, text}] into {hash: symbol|None} using DeepSeek.

    items are news that failed keyword attribution. Only explicit ETF/theme
    relevance maps to a pool code; everything else stays NONE.
    """
    if not items:
        return {}
    settings = get_settings()
    cache_key = f"{time.strftime('%Y-%m-%d')}:attr"
    cached = _ATTRIBUTION_CACHE.get(cache_key)
    if cached and time.time() - cached[0] < _CACHE_TTL:
        return {h: cached[1].get(h) for h in {i["content_hash"] for i in items}}

    symbols_desc = "、".join(
        f"{code}({','.join(kws[:2])})" for code, kws in ETF_KEYWORDS.items()
    )
    system = (
        "你是财经新闻与A股ETF池的归属分类器。候选池："
        f"{symbols_desc}。"
        "规则：只有新闻明确围绕某只ETF或其对应指数/主题时才归属（如黄金/金价→518880、"
        "纳指/纳斯达克→513100、创业板→159915、科创50/科创板→588000、沪深300→510300、"
        "中证500→510500、红利/高股息→512890、国债/利率债→511010）；"
        "仅泛泛提及（如“美股”“市场”“科技股”）必须返回NONE。宁可少归，不要误归。"
        '只输出JSON：{"items":[{"index":1,"symbol":"518880"}]}，index 从 1 开始。'
    )
    results: dict[str, str | None] = {}
    valid = set(ETF_KEYWORDS) | {"NONE"}
    for start in range(0, len(items), _BATCH):
        chunk = items[start : start + _BATCH]
        lines = "\n".join(f"{i+1}: {it['text'][:180]}" for i, it in enumerate(chunk))
        try:
            data = _parse_json(_call_llm(system, f"新闻列表：\n{lines}"))
        except Exception as exc:  # noqa: BLE001
            logger.warning("LLM attribution failed (%s); keeping NONE", exc)
            return results
        for row in (data.get("items") or []):
            try:
                idx = int(row.get("index")) - 1
            except (TypeError, ValueError):
                continue
            if 0 <= idx < len(chunk):
                symbol = str(row.get("symbol", "NONE")).upper()
                results[chunk[idx]["content_hash"]] = symbol if symbol in valid and symbol != "NONE" else None
    _ATTRIBUTION_CACHE[cache_key] = (time.time(), results)
    return results


def classify_sentiment(symbol: str, texts: list[str]) -> list[dict] | None:
    """Three-way sentiment for one ETF's news. Returns normalized items."""
    if not texts:
        return None
    settings = get_settings()
    cache_key = f"{symbol}:{time.strftime('%Y-%m-%d')}"
    cached = _SENTIMENT_CACHE.get(cache_key)
    if cached and time.time() - cached[0] < _CACHE_TTL:
        return cached[1]
    system = (
        "你是财经新闻情绪分类器。对每一条新闻判断其对该ETF相关消息的情绪倾向，"
        '只输出JSON：{"items":[{"index":1,"sentiment":"positive"}]}，'
        "sentiment ∈ positive/neutral/negative，index 从 1 开始。"
    )
    lines = "\n".join(f"{i+1}: {t[:160]}" for i, t in enumerate(texts[:50]))
    try:
        data = _parse_json(_call_llm(system, f"新闻列表：\n{lines}"))
    except Exception as exc:  # noqa: BLE001
        logger.warning("LLM sentiment failed for %s (%s); falling back to lexicon", symbol, exc)
        return None
    out: list[dict] = []
    for row in (data.get("items") or []):
        try:
            idx = int(row.get("index")) - 1
        except (TypeError, ValueError):
            continue
        sent = str(row.get("sentiment", "neutral")).lower()
        if sent not in {"positive", "neutral", "negative"}:
            sent = "neutral"
        if 0 <= idx < len(texts[:50]):
            out.append({"index": idx, "sentiment": sent})
    if not out:
        return None
    _SENTIMENT_CACHE[cache_key] = (time.time(), out)
    return out
