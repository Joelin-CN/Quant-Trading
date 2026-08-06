"""Daily / minute / news collection into data/market and MySQL."""

from __future__ import annotations

import hashlib
import logging
import time
from datetime import datetime, timedelta

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_session_factory
from app.data import cleaning, fetchers, store
from app.data.sentiment import tag_news_symbol
from app.models import AuditLog, NewsArticle

logger = logging.getLogger(__name__)
_minute_live_cache: dict[str, tuple[float, int]] = {}
_MINUTE_LIVE_TTL = 60.0  # seconds


def audit(session: Session, action: str, detail: dict | None = None) -> None:
    session.add(AuditLog(user_action=action, detail=detail or {}))
    session.commit()


def collect_daily(symbols: list[str], force: bool = False) -> dict:
    """Fetch full daily history (qfq) for symbols and persist parquet."""
    store.ensure_dirs()
    summary: dict[str, dict] = {}
    session = get_session_factory()()
    try:
        for symbol in symbols:
            try:
                raw = fetchers.fetch_daily(symbol)
                df = cleaning.clean_daily(raw)
                try:
                    dividends = fetchers.fetch_dividends(symbol)
                    df = cleaning.apply_qfq(df, dividends)
                    df = cleaning.clean_daily(df)
                except Exception as exc:  # noqa: BLE001
                    logger.warning("dividend adjustment skipped for %s: %s", symbol, exc)
                store.write_daily(symbol, df[store.DAILY_COLUMNS])
                summary[symbol] = {
                    "rows": int(len(df)),
                    "start": str(df["date"].min().date()) if not df.empty else None,
                    "end": str(df["date"].max().date()) if not df.empty else None,
                    "gaps": len(cleaning.daily_gaps(df)),
                }
                logger.info("daily %s: %s rows (%s -> %s)", symbol, len(df),
                            summary[symbol]["start"], summary[symbol]["end"])
            except Exception as exc:  # noqa: BLE001
                summary[symbol] = {"error": str(exc)[:200]}
                logger.exception("daily collection failed for %s", symbol)
        audit(session, "collect_daily", {"symbols": len(symbols), "summary": summary})
    finally:
        session.close()
    return summary


def collect_minute(symbols: list[str], periods: list[str], lookback_days: int = 7) -> dict:
    """Incremental minute collection. Append only bars newer than stored data."""
    store.ensure_dirs()
    summary: dict[str, dict] = {}
    end = datetime.now().strftime("%Y-%m-%d 15:30:00")
    for symbol in symbols:
        for period in periods:
            existing = store.read_minute(symbol, period)
            if existing.empty or existing["datetime"].empty:
                start = (datetime.now() - timedelta(days=30)).strftime("%Y-%m-%d 09:00:00")
            else:
                last = existing["datetime"].max()
                start = (last - timedelta(days=lookback_days)).strftime("%Y-%m-%d 09:00:00")
            try:
                raw = fetchers.fetch_minute(symbol, period, start, end)
                df = cleaning.clean_minute(raw)
                combined = pd.concat([existing, df], ignore_index=True)
                combined = cleaning.clean_minute(combined)
                store.write_minute(symbol, period, combined)
                summary[f"{symbol}_{period}m"] = {
                    "rows": int(len(combined)),
                    "start": str(combined["datetime"].min()) if not combined.empty else None,
                    "end": str(combined["datetime"].max()) if not combined.empty else None,
                }
            except Exception as exc:  # noqa: BLE001
                summary[f"{symbol}_{period}m"] = {"error": str(exc)[:200]}
    session = get_session_factory()()
    try:
        audit(session, "collect_minute", {"summary": summary})
    finally:
        session.close()
    return summary


def refresh_minute_live(symbol: str, period: str, ttl: float = _MINUTE_LIVE_TTL) -> int:
    """Fetch the latest minute bars from Sina, merge into parquet (60s cache).

    Returns the total row count after merge. Used by /market/bars?live=true so
    intraday charts track the latest data without waiting for the daily job.
    """
    cache_key = f"{symbol}_{period}"
    now = time.time()
    cached = _minute_live_cache.get(cache_key)
    if cached and now - cached[0] < ttl:
        return cached[1]
    existing = store.read_minute(symbol, period)
    raw = fetchers.fetch_minute(symbol, period, "", "")
    df = cleaning.clean_minute(raw)
    combined = cleaning.clean_minute(pd.concat([existing, df], ignore_index=True))
    store.write_minute(symbol, period, combined)
    _minute_live_cache[cache_key] = (now, int(len(combined)))
    return int(len(combined))


def _hash(title: str, content: str) -> str:
    return hashlib.sha1(f"{title}|{content[:200]}".encode("utf-8")).hexdigest()


def _store_articles(session: Session, rows: list[dict], source: str) -> int:
    added = 0
    seen: set[str] = set()
    for row in rows:
        title = (row.get("title") or "").strip()
        content = (row.get("content") or "").strip()
        if not title and not content:
            continue
        digest = _hash(title, content)
        if digest in seen:
            continue  # duplicate within the same batch
        seen.add(digest)
        exists = session.execute(
            select(NewsArticle.id).where(NewsArticle.content_hash == digest)
        ).first()
        if exists:
            continue
        published = row.get("published_at")
        if published is not None and pd.isna(published):
            published = None
        if published is None:
            # Sources without timestamps (e.g. caixin) are counted on collection day.
            published = datetime.now()
        symbol = row.get("symbol")
        if symbol is None:
            symbol = tag_news_symbol(f"{title} {content}")
        session.add(
            NewsArticle(
                source=source,
                title=title[:500],
                content=content,
                content_hash=digest,
                url=(row.get("url") or "")[:500],
                symbol=symbol,
                published_at=published,
            )
        )
        added += 1
    session.flush()  # make new rows visible to later batches in the same session
    return added


def collect_news(symbols: list[str]) -> dict:
    """Collect per-symbol ETF news plus multi-platform global feeds into MySQL."""
    session = get_session_factory()()
    result: dict = {}
    try:
        total = 0
        # P0-1: per-symbol Eastmoney news via direct API (bypasses akshare regex bug).
        for symbol in symbols:
            try:
                df = fetchers.fetch_news_em_direct(symbol, page_size=50)
                rows = [
                    {
                        "title": r.get("title"),
                        "content": r.get("content"),
                        "url": r.get("url"),
                        "published_at": r.get("published_at"),
                        "symbol": symbol,
                    }
                    for _, r in df.iterrows()
                ]
                added = _store_articles(session, rows, "eastmoney_etf")
                result[symbol] = {"fetched": len(rows), "added": added}
                total += added
            except Exception as exc:  # noqa: BLE001
                result[symbol] = {"error": str(exc)[:200]}
        # P0-2: additional free global news sources (all verified reachable).
        for name, fn in (
            ("sina", fetchers.fetch_news_sina),
            ("ths", fetchers.fetch_news_ths),
            ("futu", fetchers.fetch_news_futu),
            ("eastmoney_cjzc", fetchers.fetch_news_cjzc_em),
            ("caixin", fetchers.fetch_news_main_cx),
            ("shmet", fetchers.fetch_news_shmet),
        ):
            try:
                df = fn()
                rows = [
                    {
                        "title": r.get("title"),
                        "content": r.get("content"),
                        "url": r.get("url"),
                        "published_at": r.get("published_at"),
                    }
                    for _, r in df.iterrows()
                ]
                added = _store_articles(session, rows, name)
                result[name] = {"fetched": len(rows), "added": added}
                total += added
            except Exception as exc:  # noqa: BLE001
                result[name] = {"error": str(exc)[:200]}
        try:
            cls = fetchers.fetch_global_cls()
            rows = [
                {
                    "title": r.get("标题") or r.get("内容") or "",
                    "content": r.get("内容") or "",
                    "published_at": pd.to_datetime(r.get("发布时间"), errors="coerce"),
                }
                for _, r in cls.iterrows()
            ]
            total += _store_articles(session, rows, "cls")
            result["global_cls"] = {"fetched": len(rows)}
        except Exception as exc:  # noqa: BLE001
            result["global_cls"] = {"error": str(exc)[:200]}
        try:
            em = fetchers.fetch_global_em()
            rows = [
                {
                    "title": r.get("标题") or r.get("摘要") or "",
                    "content": r.get("摘要") or "",
                    "published_at": pd.to_datetime(r.get("发布时间"), errors="coerce"),
                }
                for _, r in em.iterrows()
            ]
            total += _store_articles(session, rows, "eastmoney_global")
            result["global_em"] = {"fetched": len(rows)}
        except Exception as exc:  # noqa: BLE001
            result["global_em"] = {"error": str(exc)[:200]}
        session.commit()
        audit(session, "collect_news", {"total_added": total})
    finally:
        session.close()
    return result


def collect_market_structure(heavy: bool = False) -> dict:
    """Collect market-structure proxies for sentiment (best effort).

    Light mode (default) only calls the reliable/fast endpoints; heavy mode
    additionally probes limit-up/down pools, hot rank and market activity.
    """
    out: dict = {}
    date_str = fetchers.last_trading_day()
    if heavy:
        try:
            spot = fetchers.fetch_spot_em()
            out["spot"] = {"rows": int(len(spot))}
        except Exception as exc:  # noqa: BLE001
            out["spot"] = {"error": str(exc)[:200]}
        for name, fn in (
            ("zt_pool", lambda: fetchers.fetch_zt_pool(date_str)),
            ("dt_pool", lambda: fetchers.fetch_dt_pool(date_str)),
        ):
            try:
                df = fn()
                out[name] = {"rows": int(len(df))}
            except Exception as exc:  # noqa: BLE001
                out[name] = {"error": str(exc)[:200]}
        try:
            out["activity"] = fetchers.fetch_market_activity()
        except Exception as exc:  # noqa: BLE001
            out["activity"] = {"error": str(exc)[:200]}
        try:
            hot = fetchers.fetch_hot_rank_em()
            out["hot_rank"] = {"rows": int(len(hot))}
        except Exception as exc:  # noqa: BLE001
            out["hot_rank"] = {"error": str(exc)[:200]}
    try:
        hsgt = fetchers.fetch_hsgt_summary()
        hsgt = hsgt.dropna(subset=["资金净流入"])
        hsgt["资金净流入"] = pd.to_numeric(hsgt["资金净流入"], errors="coerce")
        net = float(hsgt["资金净流入"].sum())
        adv = int(hsgt["上涨数"].iloc[0]) if "上涨数" in hsgt.columns and not hsgt.empty else 0
        dec = int(hsgt["下跌数"].iloc[0]) if "下跌数" in hsgt.columns and not hsgt.empty else 0
        out["hsgt"] = {
            "rows": int(len(hsgt)),
            "net_flow": round(net, 2),
            "advance": adv,
            "decline": dec,
        }
    except Exception as exc:  # noqa: BLE001
        out["hsgt"] = {"error": str(exc)[:200]}
    session = get_session_factory()()
    try:
        audit(session, "collect_market_structure", {"date": date_str, "summary": out})
    finally:
        session.close()
    return out
