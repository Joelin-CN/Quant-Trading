"""Core configuration / DB smoke tests."""

from app.core.config import get_settings


def test_settings_load():
    settings = get_settings()
    assert settings.app_name
    assert settings.resolved_data_dir.name == "data"


def test_models_metadata_has_tables():
    import app.models  # noqa: F401  (registers all models)
    from app.core.db import Base

    names = Base.metadata.tables.keys()
    for expected in [
        "etf_pool",
        "params",
        "signals",
        "orders",
        "paper_positions",
        "paper_account",
        "news_articles",
        "sentiment_scores",
        "backtest_runs",
        "audit_logs",
        "notifications",
    ]:
        assert expected in names, f"missing table {expected}"
