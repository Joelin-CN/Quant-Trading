"""DeepSeek news classifier tests (LLM calls mocked)."""

from app.data import news_classifier


def test_classify_symbols_parses(monkeypatch):
    monkeypatch.setattr(
        news_classifier,
        "_call_llm",
        lambda system, user: '{"items":[{"index":1,"symbol":"518880"},{"index":2,"symbol":"NONE"}]}',
    )
    items = [
        {"content_hash": "a", "text": "金价暴涨"},
        {"content_hash": "b", "text": "美股大涨"},
    ]
    out = news_classifier.classify_symbols(items)
    assert out["a"] == "518880"
    assert out["b"] is None


def test_classify_symbols_invalid_symbol_normalized(monkeypatch):
    monkeypatch.setattr(
        news_classifier,
        "_call_llm",
        lambda system, user: '{"items":[{"index":1,"symbol":"999999"}]}',
    )
    out = news_classifier.classify_symbols([{"content_hash": "x", "text": "任意"}])
    assert out["x"] is None


def test_classify_sentiment_maps(monkeypatch):
    monkeypatch.setattr(
        news_classifier,
        "_call_llm",
        lambda system, user: (
            '{"items":[{"index":1,"sentiment":"positive"},{"index":2,"sentiment":"neutral"},'
            '{"index":3,"sentiment":"negative"}]}'
        ),
    )
    out = news_classifier.classify_sentiment("518880", ["a", "b", "c"])
    assert out is not None
    assert [i["sentiment"] for i in out] == ["positive", "neutral", "negative"]


def test_classify_sentiment_falls_back(monkeypatch):
    def boom(system, user):
        raise RuntimeError("upstream down")

    monkeypatch.setattr(news_classifier, "_call_llm", boom)
    assert news_classifier.classify_sentiment("518880", ["a"]) is None

