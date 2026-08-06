"""One-shot daily collection: daily bars, news, market structure, sentiment.

Usage (from backend/):
    python scripts/collect_all.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.core.defaults import DEFAULT_POOL  # noqa: E402
from app.core.db import get_session_factory  # noqa: E402
from app.data.collector import (  # noqa: E402
    collect_daily,
    collect_market_structure,
    collect_minute,
    collect_news,
)
from app.data.sentiment import compute_sentiment_snapshot  # noqa: E402
from app.services.param_service import load_groups  # noqa: E402


def main() -> None:
    symbols = [p["symbol"] for p in DEFAULT_POOL]
    print("daily:", json.dumps(collect_daily(symbols), ensure_ascii=False)[:400])
    session = get_session_factory()()
    try:
        groups = load_groups(session)
        periods = [str(p) for p in groups.get("data", {}).get("minute_periods", [1, 5, 15, 30, 60])]
    finally:
        session.close()
    print("minute:", json.dumps(collect_minute(symbols, periods), ensure_ascii=False)[:400])
    print("news:", json.dumps(collect_news(symbols), ensure_ascii=False)[:400])
    structure = collect_market_structure()
    session = get_session_factory()()
    try:
        print("sentiment:", json.dumps(compute_sentiment_snapshot(session, structure), ensure_ascii=False))
    finally:
        session.close()
    print("COLLECT ALL COMPLETE")


if __name__ == "__main__":
    main()

