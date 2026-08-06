"""Keyword service tests: LLM path, fallback path, caching."""

from datetime import datetime, timedelta

from app.core.config import get_settings
from app.models import NewsArticle
from app.services import keyword_service


def _seed_news(db_session):
    db_session.query(NewsArticle).delete()
    db_session.add_all(
        [
            NewsArticle(
                source="cls",
                title=f"科技板块大涨第{i}天",
                content="人工智能产业链持续反弹，市场情绪高涨",
                content_hash=f"h{i}",
                published_at=datetime.now() - timedelta(hours=i),
            )
            for i in range(3)
        ]
    )
    db_session.commit()


def test_lexicon_fallback_without_key(db_session, monkeypatch):
    monkeypatch.setattr(get_settings(), "deepseek_api_key", "")
    _seed_news(db_session)
    items = keyword_service.get_keywords(db_session, limit=10)
    assert items, "lexicon fallback should return words"
    assert all("word" in i and "value" in i for i in items)
    assert keyword_service.current_method(db_session) == "lexicon"


def test_llm_path_parses_json(db_session, monkeypatch):
    monkeypatch.setattr(get_settings(), "deepseek_api_key", "sk-test")
    _seed_news(db_session)
    calls = {"n": 0}

    def fake_llm(session, limit, scope="ALL"):
        calls["n"] += 1
        return [
            {"word": "科技股", "value": 90, "sentiment": "positive"},
            {"word": "上涨", "value": 85, "sentiment": "positive"},
        ]

    monkeypatch.setattr(keyword_service, "_extract_with_llm", fake_llm)
    first = keyword_service.get_keywords(db_session, limit=10)
    second = keyword_service.get_keywords(db_session, limit=10)
    assert calls["n"] == 1, "cache should prevent a second LLM call"
    assert [i["word"] for i in first] == ["科技股", "上涨"]
    assert first[0]["sentiment"] == "positive"
    assert second == first


def test_llm_failure_falls_back(db_session, monkeypatch):
    monkeypatch.setattr(get_settings(), "deepseek_api_key", "sk-test")
    _seed_news(db_session)

    def boom(session, limit):
        raise RuntimeError("upstream down")

    monkeypatch.setattr(keyword_service, "_extract_with_llm", boom)
    items = keyword_service.get_keywords(db_session, limit=10)
    assert items, "should degrade to lexicon on LLM failure"
    assert all(i["word"] for i in items)


def test_parse_llm_json_normalization():
    raw = '```json\n{"keywords":[{"word":"上涨","value":95,"sentiment":"positive"},{"word":"亏损","value":60,"sentiment":"negative"},{"word":"x","value":200,"sentiment":"weird"}]}\n```'
    items = keyword_service._parse_llm_json(raw, 10)
    assert items[0]["sentiment"] == "positive"
    assert items[1]["sentiment"] == "negative"
    assert items[2]["value"] == 100  # clamped
    assert items[2]["sentiment"] == "neutral"  # unknown normalized


def test_get_keywords_symbol_scope(db_session, monkeypatch):
    from datetime import datetime

    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "deepseek_api_key", "")
    db_session.query(NewsArticle).delete()
    db_session.add_all(
        [
            NewsArticle(
                source="eastmoney_etf",
                title="金价暴涨黄金ETF连续净流入",
                content="避险需求推升黄金",
                content_hash="k1",
                symbol="518880",
                published_at=datetime.now(),
            ),
            NewsArticle(
                source="eastmoney_etf",
                title="沪深300蓝筹表现强势",
                content="权重股领涨",
                content_hash="k2",
                symbol="510300",
                published_at=datetime.now(),
            ),
        ]
    )
    db_session.commit()

    gold = [w["word"] for w in keyword_service.get_keywords(db_session, 20, "518880")]
    hs300 = [w["word"] for w in keyword_service.get_keywords(db_session, 20, "510300")]
    assert "净流入" in gold
    assert "强势" not in gold
    assert "强势" in hs300
    assert "净流入" not in hs300
