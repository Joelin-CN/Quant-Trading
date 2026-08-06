"""Pytest fixtures: point the app at a temporary SQLite database."""

import os
from pathlib import Path

os.environ["DATABASE_URL"] = f"sqlite:///{Path(__file__).parent / 'test.db'}"
os.environ["APP_ENV"] = "test"
os.environ["DEEPSEEK_API_KEY"] = ""

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.db import Base, get_engine, get_session_factory, reset_engine  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _prepare_db():
    reset_engine()
    test_db = Path(__file__).parent / "test.db"
    if test_db.exists():
        test_db.unlink()
    Base.metadata.create_all(bind=get_engine())
    yield
    get_engine().dispose()
    if test_db.exists():
        test_db.unlink()


@pytest.fixture()
def db_session():
    session = get_session_factory()()
    yield session
    session.close()


@pytest.fixture()
def client():
    from app.main import app

    with TestClient(app) as c:
        yield c


@pytest.fixture(autouse=True)
def _clear_keyword_cache():
    """LLM/keyword services use module-level TTL caches; reset between tests."""
    from app.services import keyword_service
    from app.data import news_classifier

    keyword_service._CACHE.clear()
    news_classifier._ATTRIBUTION_CACHE.clear()
    news_classifier._SENTIMENT_CACHE.clear()
    yield
