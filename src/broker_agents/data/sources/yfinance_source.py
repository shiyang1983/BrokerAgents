"""YFinance data source implementation."""

import asyncio
from datetime import datetime
from typing import Optional

import pandas as pd
import structlog
import yfinance as yf

from broker_agents.data.cache import DataCache, get_cache
from broker_agents.data.rate_limiter import RateLimiter, get_rate_limiter
from broker_agents.data.sources.base_source import (
    BaseDataSource,
    CompanyInfo,
    NormalizedQuote,
)

logger = structlog.get_logger()


class YFinanceSource(BaseDataSource):
    """Data source using yfinance library."""

    def __init__(
        self,
        rate_limiter: Optional[RateLimiter] = None,
        cache: Optional[DataCache] = None,
    ):
        super().__init__(
            name="yfinance",
            rate_limiter=rate_limiter or get_rate_limiter("yfinance"),
            cache=cache or get_cache(),
        )
        self.logger = logger.bind(source="yfinance")

    async def get_historical_data(
        self,
        symbol: str,
        period: str = "1y",
        interval: str = "1d",
    ) -> pd.DataFrame:
        """Fetch historical OHLCV data from yfinance."""
        # Determine cache type based on interval
        if interval in ("1m", "5m", "15m", "30m", "1h"):
            cache_type = "historical_intraday"
        else:
            cache_type = "historical_daily"

        # Check cache
        cache_key = self._cache_key(
            "historical", symbol=symbol, period=period, interval=interval
        )
        cached = await self.cache.get(cache_key, cache_type)
        if cached is not None:
            return pd.DataFrame(cached)

        # Rate limit
        await self.rate_limiter.acquire()

        # Fetch data in thread pool (yfinance is sync)
        loop = asyncio.get_event_loop()
        df = await loop.run_in_executor(
            None, self._fetch_historical, symbol, period, interval
        )

        # Cache the result
        if not df.empty:
            await self.cache.set(cache_key, df.to_dict("records"), cache_type)

        return df

    def _fetch_historical(
        self, symbol: str, period: str, interval: str
    ) -> pd.DataFrame:
        """Synchronous historical data fetch."""
        try:
            ticker = yf.Ticker(symbol)
            df = ticker.history(period=period, interval=interval)

            if df.empty:
                return pd.DataFrame()

            # Normalize column names
            df = df.reset_index()
            df.columns = [c.lower().replace(" ", "_") for c in df.columns]

            # Rename columns to standard format
            column_map = {
                "date": "timestamp",
                "datetime": "timestamp",
                "adj_close": "adjusted_close",
            }
            df = df.rename(columns=column_map)

            # Ensure required columns
            required = ["timestamp", "open", "high", "low", "close", "volume"]
            for col in required:
                if col not in df.columns:
                    self.logger.warning(f"Missing column: {col}")

            # Select and order columns
            columns = ["timestamp", "open", "high", "low", "close", "volume"]
            if "adjusted_close" in df.columns:
                columns.append("adjusted_close")

            df = df[[c for c in columns if c in df.columns]]

            return df

        except Exception as e:
            self.logger.error("Historical fetch error", symbol=symbol, error=str(e))
            return pd.DataFrame()

    async def get_quote(self, symbol: str) -> NormalizedQuote:
        """Fetch current quote from yfinance."""
        # Check cache
        cache_key = self._cache_key("quote", symbol=symbol)
        cached = await self.cache.get(cache_key, "quote")
        if cached is not None:
            return NormalizedQuote(**cached)

        # Rate limit
        await self.rate_limiter.acquire()

        # Fetch data
        loop = asyncio.get_event_loop()
        quote = await loop.run_in_executor(None, self._fetch_quote, symbol)

        # Cache the result
        if quote:
            await self.cache.set(cache_key, quote.__dict__, "quote")

        return quote

    def _fetch_quote(self, symbol: str) -> NormalizedQuote:
        """Synchronous quote fetch."""
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info

            # Get fast info for current price
            fast_info = ticker.fast_info

            price = fast_info.get("lastPrice", 0) or info.get("currentPrice", 0)
            prev_close = fast_info.get("previousClose", 0) or info.get(
                "previousClose", 0
            )

            if prev_close and price:
                change = price - prev_close
                change_percent = (change / prev_close) * 100
            else:
                change = 0
                change_percent = 0

            return NormalizedQuote(
                symbol=symbol,
                timestamp=datetime.now(),
                price=price,
                change=change,
                change_percent=change_percent,
                volume=fast_info.get("lastVolume", 0) or info.get("volume", 0),
                market_cap=info.get("marketCap"),
                day_high=fast_info.get("dayHigh") or info.get("dayHigh"),
                day_low=fast_info.get("dayLow") or info.get("dayLow"),
                year_high=fast_info.get("yearHigh") or info.get("fiftyTwoWeekHigh"),
                year_low=fast_info.get("yearLow") or info.get("fiftyTwoWeekLow"),
                source="yfinance",
            )

        except Exception as e:
            self.logger.error("Quote fetch error", symbol=symbol, error=str(e))
            return NormalizedQuote(
                symbol=symbol,
                timestamp=datetime.now(),
                price=0,
                change=0,
                change_percent=0,
                volume=0,
                source="yfinance",
            )

    async def get_company_info(self, symbol: str) -> CompanyInfo:
        """Fetch company information from yfinance."""
        # Check cache
        cache_key = self._cache_key("company_info", symbol=symbol)
        cached = await self.cache.get(cache_key, "company_info")
        if cached is not None:
            return CompanyInfo(**cached)

        # Rate limit
        await self.rate_limiter.acquire()

        # Fetch data
        loop = asyncio.get_event_loop()
        info = await loop.run_in_executor(None, self._fetch_company_info, symbol)

        # Cache the result
        if info:
            await self.cache.set(cache_key, info.__dict__, "company_info")

        return info

    def _fetch_company_info(self, symbol: str) -> CompanyInfo:
        """Synchronous company info fetch."""
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info

            return CompanyInfo(
                symbol=symbol,
                name=info.get("shortName") or info.get("longName", symbol),
                sector=info.get("sector"),
                industry=info.get("industry"),
                market_cap=info.get("marketCap"),
                exchange=info.get("exchange"),
                description=info.get("longBusinessSummary"),
                website=info.get("website"),
                employees=info.get("fullTimeEmployees"),
                source="yfinance",
            )

        except Exception as e:
            self.logger.error("Company info fetch error", symbol=symbol, error=str(e))
            return CompanyInfo(
                symbol=symbol,
                name=symbol,
                source="yfinance",
            )

    async def get_fundamentals(self, symbol: str) -> dict:
        """Fetch fundamental stats for a stock."""
        # Check cache
        cache_key = self._cache_key("fundamentals", symbol=symbol)
        cached = await self.cache.get(cache_key, "company_info")  # Use same TTL as company_info
        if cached is not None:
            return cached

        # Rate limit
        await self.rate_limiter.acquire()

        # Fetch data
        loop = asyncio.get_event_loop()
        fundamentals = await loop.run_in_executor(None, self._fetch_fundamentals, symbol)

        # Cache the result
        if fundamentals:
            await self.cache.set(cache_key, fundamentals, "company_info")

        return fundamentals

    def _fetch_fundamentals(self, symbol: str) -> dict:
        """Synchronous fundamentals fetch."""
        try:
            ticker = yf.Ticker(symbol)
            info = ticker.info

            # Calculate additional metrics
            price = info.get("currentPrice") or info.get("regularMarketPrice", 0)
            eps = info.get("trailingEps")
            pe_ratio = info.get("trailingPE") or (price / eps if eps and eps > 0 else None)

            return {
                "symbol": symbol,
                "name": info.get("shortName") or info.get("longName", symbol),
                "sector": info.get("sector"),
                "industry": info.get("industry"),
                "description": info.get("longBusinessSummary", "")[:500] + "..." if info.get("longBusinessSummary") else None,
                "website": info.get("website"),

                # Price metrics
                "price": price,
                "previous_close": info.get("previousClose"),
                "day_high": info.get("dayHigh"),
                "day_low": info.get("dayLow"),
                "fifty_two_week_high": info.get("fiftyTwoWeekHigh"),
                "fifty_two_week_low": info.get("fiftyTwoWeekLow"),

                # Valuation metrics
                "market_cap": info.get("marketCap"),
                "enterprise_value": info.get("enterpriseValue"),
                "pe_ratio": pe_ratio,
                "forward_pe": info.get("forwardPE"),
                "peg_ratio": info.get("pegRatio"),
                "price_to_book": info.get("priceToBook"),
                "price_to_sales": info.get("priceToSalesTrailing12Months"),

                # Profitability
                "eps": eps,
                "forward_eps": info.get("forwardEps"),
                "revenue": info.get("totalRevenue"),
                "revenue_per_share": info.get("revenuePerShare"),
                "gross_profit": info.get("grossProfits"),
                "profit_margin": info.get("profitMargins"),
                "operating_margin": info.get("operatingMargins"),
                "return_on_equity": info.get("returnOnEquity"),
                "return_on_assets": info.get("returnOnAssets"),

                # Dividends
                "dividend_yield": info.get("dividendYield"),
                "dividend_rate": info.get("dividendRate"),
                "payout_ratio": info.get("payoutRatio"),
                "ex_dividend_date": info.get("exDividendDate"),

                # Financial health
                "total_cash": info.get("totalCash"),
                "total_debt": info.get("totalDebt"),
                "debt_to_equity": info.get("debtToEquity"),
                "current_ratio": info.get("currentRatio"),
                "quick_ratio": info.get("quickRatio"),
                "free_cash_flow": info.get("freeCashflow"),

                # Growth
                "earnings_growth": info.get("earningsGrowth"),
                "revenue_growth": info.get("revenueGrowth"),

                # Analyst ratings
                "target_high_price": info.get("targetHighPrice"),
                "target_low_price": info.get("targetLowPrice"),
                "target_mean_price": info.get("targetMeanPrice"),
                "recommendation_mean": info.get("recommendationMean"),
                "recommendation_key": info.get("recommendationKey"),
                "number_of_analyst_opinions": info.get("numberOfAnalystOpinions"),

                # Other
                "beta": info.get("beta"),
                "shares_outstanding": info.get("sharesOutstanding"),
                "float_shares": info.get("floatShares"),
                "avg_volume": info.get("averageVolume"),
                "avg_volume_10d": info.get("averageVolume10days"),

                "source": "yfinance",
            }

        except Exception as e:
            self.logger.error("Fundamentals fetch error", symbol=symbol, error=str(e))
            return {"symbol": symbol, "error": str(e), "source": "yfinance"}

    async def get_top_movers(
        self, limit: int = 10
    ) -> dict[str, list[dict]]:
        """Get top gainers, losers, and most active stocks."""
        # Check cache
        cache_key = self._cache_key("top_movers", limit=limit)
        cached = await self.cache.get(cache_key, "top_movers")
        if cached is not None:
            return cached

        # Rate limit
        await self.rate_limiter.acquire()

        # Fetch data
        loop = asyncio.get_event_loop()
        movers = await loop.run_in_executor(None, self._fetch_top_movers, limit)

        # Cache the result
        await self.cache.set(cache_key, movers, "top_movers")

        return movers

    def _fetch_top_movers(self, limit: int) -> dict[str, list[dict]]:
        """Synchronous top movers fetch using yfinance screener."""
        import warnings

        gainers = []
        losers = []
        most_active = []

        def extract_quotes(data: dict) -> list[dict]:
            """Extract and normalize quote data from screener response."""
            quotes = data.get("quotes", [])
            result = []
            for quote in quotes:
                result.append({
                    "symbol": quote.get("symbol", ""),
                    "name": quote.get("shortName") or quote.get("displayName") or quote.get("symbol", ""),
                    "price": quote.get("regularMarketPrice", 0),
                    "change": quote.get("regularMarketChange", 0),
                    "change_percent": quote.get("regularMarketChangePercent", 0),
                    "volume": quote.get("regularMarketVolume", 0),
                    "market_cap": quote.get("marketCap"),
                    "sector": quote.get("sector"),
                })
            return result

        # Suppress deprecation warning for 'count' parameter
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)

            # Fetch day gainers
            try:
                gainers_data = yf.screen('day_gainers', count=limit)
                gainers = extract_quotes(gainers_data)
            except Exception as e:
                self.logger.warning("Failed to fetch gainers", error=str(e))

            # Fetch day losers
            try:
                losers_data = yf.screen('day_losers', count=limit)
                losers = extract_quotes(losers_data)
            except Exception as e:
                self.logger.warning("Failed to fetch losers", error=str(e))

            # Fetch most active
            try:
                active_data = yf.screen('most_actives', count=limit)
                most_active = extract_quotes(active_data)
            except Exception as e:
                self.logger.warning("Failed to fetch most active", error=str(e))

        return {
            "gainers": gainers,
            "losers": losers,
            "most_active": most_active,
        }


# Singleton instance
_yfinance_source: Optional[YFinanceSource] = None


def get_yfinance_source() -> YFinanceSource:
    """Get the singleton YFinance source instance."""
    global _yfinance_source
    if _yfinance_source is None:
        _yfinance_source = YFinanceSource()
    return _yfinance_source
