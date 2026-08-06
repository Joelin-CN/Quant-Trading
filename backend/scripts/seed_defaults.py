"""Seed default ETF pool and parameters.

Usage (from backend/):
    python scripts/seed_defaults.py
"""

import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy import select  # noqa: E402

from app.core.db import get_session_factory  # noqa: E402
from app.core.defaults import DEFAULT_PARAMS, DEFAULT_POOL  # noqa: E402
from app.models import EtfPool, Param  # noqa: E402


def main() -> None:
    session = get_session_factory()()
    try:
        for item in DEFAULT_POOL:
            row = session.execute(select(EtfPool).where(EtfPool.symbol == item["symbol"])).scalar_one_or_none()
            if row is None:
                session.add(EtfPool(**item))
        for group, items in DEFAULT_PARAMS.items():
            for key, value in items.items():
                row = session.execute(
                    select(Param).where(Param.group == group, Param.key == key)
                ).scalar_one_or_none()
                if row is None:
                    session.add(Param(group=group, key=key, value=value, version=1))
                else:
                    row.value = value
        session.commit()
        print("Seeded ETF pool and default params.")
    finally:
        session.close()


if __name__ == "__main__":
    main()

