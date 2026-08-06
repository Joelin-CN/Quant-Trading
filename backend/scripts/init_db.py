"""Create the MySQL database (if missing) and run Alembic migrations.

Usage (from backend/):
    python scripts/init_db.py
"""

import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import get_settings  # noqa: E402


def main() -> None:
    settings = get_settings()
    url = make_url(settings.database_url)
    if url.drivername.startswith("sqlite"):
        print(f"SQLite database: {url.database}; no CREATE DATABASE needed.")
    else:
        server_url = url.set(database="")
        engine = create_engine(server_url, pool_pre_ping=True)
        with engine.connect() as conn:
            conn.execute(
                text(
                    f"CREATE DATABASE IF NOT EXISTS `{url.database}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
            )
            conn.commit()
        print(f"Database `{url.database}` ready.")
        engine.dispose()

    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=BACKEND_ROOT,
        check=False,
    )
    if result.returncode != 0:
        sys.exit(result.returncode)
    print("Alembic migration applied.")


if __name__ == "__main__":
    main()

