"""Application settings loaded from environment / backend/.env."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]
BACKEND_ROOT = PROJECT_ROOT / "backend"


class Settings(BaseSettings):
    app_name: str = "Quant Trading API"
    app_version: str = "0.5.0"
    app_env: str = "dev"
    app_host: str = "127.0.0.1"
    app_port: int = 8000
    log_level: str = "INFO"

    # Trading mode: "paper" (paper trading, default) or "live" (real broker).
    trading_mode: Literal["paper", "live"] = "paper"
    # Hard switch for the live channel. Must be explicitly enabled via env.
    live_enabled: bool = False

    # Empty default: backend/.env must provide the real value in local dev.
    database_url: str = ""
    data_dir: str = ""
    # DeepSeek LLM keyword extraction (optional; empty key falls back to lexicon).
    deepseek_api_key: str = ""
    deepseek_base_url: str = "https://api.deepseek.com"
    deepseek_model: str = "deepseek-v4-flash"
    deepseek_timeout: int = 30

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def resolved_data_dir(self) -> Path:
        if self.data_dir:
            return Path(self.data_dir).resolve()
        return PROJECT_ROOT / "data"

    @property
    def market_data_dir(self) -> Path:
        return self.resolved_data_dir / "market"

    @property
    def log_dir(self) -> Path:
        return self.resolved_data_dir / "logs"


@lru_cache
def get_settings() -> Settings:
    return Settings()
