"""Configuration management using pydantic-settings."""

from functools import lru_cache
from typing import Optional

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Database
    database_url: str = "sqlite+aiosqlite:///./broker_agents.db"

    # API Keys (optional)
    alpha_vantage_api_key: Optional[str] = None
    finnhub_api_key: Optional[str] = None

    # Rate Limiting
    yfinance_delay_seconds: float = 2.0
    alpha_vantage_daily_limit: int = 25
    finnhub_requests_per_minute: int = 60

    # Agent Configuration
    market_scan_interval_minutes: int = 2
    technical_analysis_interval_minutes: int = 1
    sentiment_analysis_interval_minutes: int = 5
    ipo_check_interval_hours: int = 1

    # Watchlist
    default_watchlist: list[str] = [
        "AAPL", "GOOGL", "MSFT", "AMZN", "TSLA", "NVDA", "META"
    ]
    market_segments: list[str] = [
        "XLK",  # Technology
        "XLF",  # Financial
        "XLV",  # Healthcare
        "XLE",  # Energy
        "XLY",  # Consumer Discretionary
    ]

    # Prediction
    prediction_short_term_days: int = 5
    prediction_medium_term_days: int = 30

    # Server
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = False

    # Logging
    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()
