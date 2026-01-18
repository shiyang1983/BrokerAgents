"""Base class for data sources."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

import pandas as pd

from broker_agents.data.cache import DataCache, generate_cache_key, get_cache
from broker_agents.data.rate_limiter import RateLimiter


@dataclass
class NormalizedOHLCV:
    """Normalized OHLCV data structure."""

    symbol: str
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int
    adjusted_close: Optional[float] = None
    source: str = ""


@dataclass
class NormalizedQuote:
    """Normalized quote data structure."""

    symbol: str
    timestamp: datetime
    price: float
    change: float
    change_percent: float
    volume: int
    market_cap: Optional[float] = None
    day_high: Optional[float] = None
    day_low: Optional[float] = None
    year_high: Optional[float] = None
    year_low: Optional[float] = None
    source: str = ""


@dataclass
class CompanyInfo:
    """Company information structure."""

    symbol: str
    name: str
    sector: Optional[str] = None
    industry: Optional[str] = None
    market_cap: Optional[float] = None
    exchange: Optional[str] = None
    description: Optional[str] = None
    website: Optional[str] = None
    employees: Optional[int] = None
    source: str = ""


class BaseDataSource(ABC):
    """Abstract base class for all data sources."""

    def __init__(
        self,
        name: str,
        rate_limiter: RateLimiter,
        cache: Optional[DataCache] = None,
    ):
        self.name = name
        self.rate_limiter = rate_limiter
        self.cache = cache or get_cache()

    @abstractmethod
    async def get_historical_data(
        self,
        symbol: str,
        period: str = "1y",
        interval: str = "1d",
    ) -> pd.DataFrame:
        """
        Fetch historical OHLCV data.

        Args:
            symbol: Stock symbol
            period: Time period (1d, 5d, 1mo, 3mo, 6mo, 1y, 2y, 5y, max)
            interval: Data interval (1m, 5m, 15m, 30m, 1h, 1d, 1wk, 1mo)

        Returns:
            DataFrame with columns: timestamp, open, high, low, close, volume, adjusted_close
        """
        pass

    @abstractmethod
    async def get_quote(self, symbol: str) -> NormalizedQuote:
        """
        Fetch current quote for a symbol.

        Args:
            symbol: Stock symbol

        Returns:
            NormalizedQuote with current price data
        """
        pass

    @abstractmethod
    async def get_company_info(self, symbol: str) -> CompanyInfo:
        """
        Fetch company information.

        Args:
            symbol: Stock symbol

        Returns:
            CompanyInfo with company details
        """
        pass

    async def get_multiple_quotes(self, symbols: list[str]) -> list[NormalizedQuote]:
        """
        Fetch quotes for multiple symbols.

        Default implementation calls get_quote for each symbol.
        Override in subclasses for batch support.
        """
        quotes = []
        for symbol in symbols:
            try:
                quote = await self.get_quote(symbol)
                quotes.append(quote)
            except Exception:
                pass
        return quotes

    def _cache_key(self, operation: str, **kwargs) -> str:
        """Generate a cache key for this source."""
        return generate_cache_key(f"{self.name}:{operation}", **kwargs)
