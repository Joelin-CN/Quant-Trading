"""Fetcher normalization tests (no network)."""

import pandas as pd

from app.data.fetchers import _normalize_sina_minute


def test_normalize_sina_minute():
    df = pd.DataFrame(
        {
            "day": ["2026-08-06 10:30:00", "2026-08-06 10:35:00"],
            "open": [1.0, 1.1],
            "high": [1.2, 1.3],
            "low": [0.9, 1.0],
            "close": [1.1, 1.2],
            "volume": [100, 200],
            "amount": [123.4, 234.5],
        }
    )
    out = _normalize_sina_minute(df)
    assert list(out.columns) == ["datetime", "open", "high", "low", "close", "volume", "amount"]
    assert out["datetime"].iloc[0] == "2026-08-06 10:30:00"


def test_normalize_sina_minute_missing_amount():
    df = pd.DataFrame(
        {
            "day": ["2026-08-06 10:30:00"],
            "open": [1.0],
            "high": [1.2],
            "low": [0.9],
            "close": [1.1],
            "volume": [100],
        }
    )
    out = _normalize_sina_minute(df)
    assert out["amount"].iloc[0] == 0.0


def test_parse_em_news_jsonp():
    from app.data.fetchers import _parse_em_news_jsonp

    text = (
        'cb_123({"result":{"cmsArticleWebOld":['
        '{"date":"2026-08-06 10:00:00","title":"金价<em>暴涨</em>","content":"黄金ETF<em>净流入</em>",'
        '"code":"12345","mediaName":"界面新闻"}]}})'
    )
    df = _parse_em_news_jsonp(text)
    assert len(df) == 1
    assert df.iloc[0]["title"] == "金价暴涨"
    assert "黄金ETF净流入" in df.iloc[0]["content"]
    assert "finance.eastmoney.com/a/12345.html" in df.iloc[0]["url"]
