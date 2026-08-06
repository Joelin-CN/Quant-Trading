"""akshare / Eastmoney data source wrappers with retry and normalization."""

from __future__ import annotations

import logging
import queue
import json
import re
import requests
import threading
import time
from datetime import datetime, timedelta

import akshare as ak
import pandas as pd

logger = logging.getLogger(__name__)

EXCHANGE_PREFIX = {
    "510300": "sh", "510500": "sh", "518880": "sh", "511010": "sh",
    "512890": "sh", "588000": "sh", "513100": "sh", "159915": "sz",
}


def _run_bounded(fn, timeout: float = 15.0):
    """Run fn in a daemon thread with a hard wall-clock timeout."""
    q: queue.Queue = queue.Queue(maxsize=1)

    def worker():
        try:
            q.put(("ok", fn()))
        except Exception as exc:  # noqa: BLE001
            q.put(("err", exc))

    t = threading.Thread(target=worker, daemon=True)
    t.start()
    try:
        status, value = q.get(timeout=timeout)
    except queue.Empty:
        raise TimeoutError(f"call exceeded {timeout}s")
    if status == "err":
        raise value
    return value


def _retry(fn, retries: int = 3, delay: float = 1.5, timeout: float = 15.0):
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            return _run_bounded(fn, timeout)
        except Exception as exc:  # noqa: BLE001 - akshare raises broadly
            last_err = exc
            logger.warning("akshare call failed (attempt %s/%s): %s", attempt + 1, retries, str(exc)[:150])
            time.sleep(delay * (attempt + 1))
    raise RuntimeError(f"akshare call failed after {retries} retries: {last_err}")


def sina_symbol(symbol: str) -> str:
    return f"{EXCHANGE_PREFIX.get(symbol, 'sh')}{symbol}"


def fetch_daily(symbol: str) -> pd.DataFrame:
    """Fetch full daily OHLCV history. Primary: Sina (works in this network)."""

    def _sina():
        df = ak.fund_etf_hist_sina(symbol=sina_symbol(symbol))
        df = df.rename(columns={"date": "date", "volume": "volume"})
        for col in ("amount",):
            if col not in df.columns:
                df[col] = 0.0
        return df[["date", "open", "high", "low", "close", "volume", "amount"]]

    return _retry(_sina)


def fetch_dividends(symbol: str) -> pd.DataFrame:
    """Fetch cumulative per-share cash dividends from Sina."""
    df = _retry(lambda: ak.fund_etf_dividend_sina(symbol=sina_symbol(symbol)))
    df = df.rename(columns={"日期": "date", "累计分红": "cum_dividend"})
    return df[["date", "cum_dividend"]]


def _normalize_sina_minute(df: pd.DataFrame) -> pd.DataFrame:
    """Normalize Sina minute columns (day/datetime) to the standard schema."""
    out = df.rename(columns={"day": "datetime"})
    for col in ("amount",):
        if col not in out.columns:
            out[col] = 0.0
    return out[["datetime", "open", "high", "low", "close", "volume", "amount"]]


def fetch_minute(symbol: str, period: str, start: str, end: str, adjust: str = "qfq") -> pd.DataFrame:
    """Fetch minute bars. Primary: Sina (works in this network, unadjusted);
    fallback: Eastmoney. period: '1','5','15','30','60'."""

    def _sina():
        df = ak.stock_zh_a_minute(symbol=sina_symbol(symbol), period=period)
        return _normalize_sina_minute(df)

    def _call():
        df = ak.fund_etf_hist_min_em(
            symbol=symbol, period=period, start_date=start, end_date=end, adjust=adjust,
        )
        df = df.rename(
            columns={
                "时间": "datetime", "开盘": "open", "收盘": "close", "最高": "high",
                "最低": "low", "成交量": "volume", "成交额": "amount",
            }
        )
        return df[["datetime", "open", "high", "low", "close", "volume", "amount"]]

    try:
        return _retry(_sina)
    except Exception:
        logger.warning("Sina minute failed for %s/%s, falling back to Eastmoney", symbol, period)
        return _retry(_call)


def fetch_spot_em() -> pd.DataFrame:
    return _retry(ak.fund_etf_spot_em)


def fetch_news_em(symbol: str) -> pd.DataFrame:
    return _retry(lambda: ak.stock_news_em(symbol=symbol), retries=1)


def _parse_em_news_jsonp(text: str) -> pd.DataFrame:
    """Parse the Eastmoney search JSONP response into standard news rows.

    Bypasses akshare 1.18.81's invalid-regex bug (r"\u3000" in str.replace).
    """
    match = re.search(r"^[^(]*\((.*)\)\s*;?\s*$", text, flags=re.S)
    if not match:
        raise ValueError("unexpected Eastmoney JSONP response")
    data = json.loads(match.group(1))
    rows = (data.get("result") or {}).get("cmsArticleWebOld") or []
    out = []
    for row in rows:
        title = re.sub(r"</?em>", "", row.get("title") or "")
        content = re.sub(r"</?em>", "", row.get("content") or "")
        out.append(
            {
                "title": title,
                "content": content,
                "published_at": row.get("date"),
                "url": f"http://finance.eastmoney.com/a/{row.get('code')}.html",
                "media_name": row.get("mediaName"),
            }
        )
    df = pd.DataFrame(out)
    if not df.empty:
        df["published_at"] = pd.to_datetime(df["published_at"], errors="coerce")
    return df


def fetch_news_em_direct(symbol: str, page_size: int = 50) -> pd.DataFrame:
    """Per-symbol ETF news from Eastmoney search API (direct, no akshare)."""
    url = "https://search-api-web.eastmoney.com/search/jsonp"
    inner_param = {
        "uid": "",
        "keyword": symbol,
        "type": ["cmsArticleWebOld"],
        "client": "web",
        "clientType": "web",
        "clientVersion": "curr",
        "param": {
            "cmsArticleWebOld": {
                "searchScope": "default",
                "sort": "time",
                "pageIndex": 1,
                "pageSize": page_size,
                "preTag": "<em>",
                "postTag": "</em>",
            }
        },
    }

    def _call():
        stamp = str(int(time.time() * 1000))
        params = {
            "cb": f"cb_{stamp}",
            "param": json.dumps(inner_param, ensure_ascii=False),
            "_": stamp,
        }
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/142.0 Safari/537.36",
            "Referer": f"https://so.eastmoney.com/news/s?keyword={symbol}",
        }
        resp = requests.get(url, params=params, headers=headers, timeout=20)
        resp.raise_for_status()
        return _parse_em_news_jsonp(resp.text)

    return _retry(_call, retries=2, timeout=25)


def _normalize_news(
    df: pd.DataFrame,
    title_col: str,
    content_col: str,
    time_col: str | None = None,
    url_col: str | None = None,
    title_fallback_content: bool = False,
) -> pd.DataFrame:
    out = pd.DataFrame()
    out["title"] = df[title_col].fillna("").astype(str)
    out["content"] = df[content_col].fillna("").astype(str)
    if title_fallback_content:
        out["title"] = out["title"].where(out["title"] != "", out["content"].str[:40])
    if time_col and time_col in df.columns:
        out["published_at"] = pd.to_datetime(df[time_col], errors="coerce")
    else:
        out["published_at"] = pd.NaT
    out["url"] = df[url_col].fillna("").astype(str) if url_col and url_col in df.columns else ""
    return out


def fetch_news_sina() -> pd.DataFrame:
    return _normalize_news(
        _retry(ak.stock_info_global_sina), "内容", "内容", "时间", title_fallback_content=True
    )


def fetch_news_ths() -> pd.DataFrame:
    return _normalize_news(
        _retry(ak.stock_info_global_ths), "标题", "内容", "发布时间", "链接", title_fallback_content=True
    )


def fetch_news_futu() -> pd.DataFrame:
    return _normalize_news(
        _retry(ak.stock_info_global_futu), "标题", "内容", "发布时间", "链接", title_fallback_content=True
    )


def fetch_news_cjzc_em() -> pd.DataFrame:
    return _normalize_news(
        _retry(ak.stock_info_cjzc_em), "标题", "摘要", "发布时间", "链接", title_fallback_content=True
    )


def fetch_news_main_cx() -> pd.DataFrame:
    return _normalize_news(_retry(ak.stock_news_main_cx), "summary", "summary", url_col="url")


def fetch_news_shmet() -> pd.DataFrame:
    return _normalize_news(_retry(ak.futures_news_shmet), "内容", "内容", "发布时间", title_fallback_content=True)


def fetch_global_cls() -> pd.DataFrame:
    return _retry(lambda: ak.stock_info_global_cls(symbol="全部"))


def fetch_global_em() -> pd.DataFrame:
    return _retry(ak.stock_info_global_em)


def fetch_hot_rank_em() -> pd.DataFrame:
    return _retry(ak.stock_hot_rank_em)


def fetch_hsgt_summary() -> pd.DataFrame:
    return _retry(ak.stock_hsgt_fund_flow_summary_em)


def fetch_zt_pool(date: str) -> pd.DataFrame:
    return _retry(lambda: ak.stock_zt_pool_em(date=date))


def fetch_dt_pool(date: str) -> pd.DataFrame:
    return _retry(lambda: ak.stock_zt_pool_dtgc_em(date=date))


def fetch_market_activity() -> dict:
    """Rise/fall counts via legulegu; fallback: aggregate A-share snapshot."""
    try:
        df = _retry(ak.stock_market_activity_legu)
        row = df.iloc[0]
        return {"advance": int(row.get("上涨", 0)), "decline": int(row.get("下跌", 0))}
    except Exception:
        try:
            snap = _retry(ak.stock_zh_a_spot_em)
            pct = pd.to_numeric(snap.get("涨跌幅", pd.Series(dtype=float)), errors="coerce").dropna()
            return {"advance": int((pct > 0).sum()), "decline": int((pct < 0).sum())}
        except Exception:
            return {"advance": 0, "decline": 0}


def last_trading_day() -> str:
    """Most recent weekday (approximation for collection date)."""
    day = datetime.now()
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    return day.strftime("%Y%m%d")
