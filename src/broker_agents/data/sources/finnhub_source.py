"""Finnhub data source for IPO and news data."""

from datetime import datetime, timedelta
from typing import Optional

import httpx
import structlog

from broker_agents.config import get_settings
from broker_agents.data.cache import DataCache, get_cache
from broker_agents.data.rate_limiter import RateLimiter, get_rate_limiter

logger = structlog.get_logger()


class FinnhubSource:
    """Data source using Finnhub API for IPO and news data."""

    BASE_URL = "https://finnhub.io/api/v1"

    def __init__(
        self,
        api_key: Optional[str] = None,
        rate_limiter: Optional[RateLimiter] = None,
        cache: Optional[DataCache] = None,
    ):
        settings = get_settings()
        self.api_key = api_key or settings.finnhub_api_key
        self.rate_limiter = rate_limiter or get_rate_limiter("finnhub")
        self.cache = cache or get_cache()
        self.logger = logger.bind(source="finnhub")

        if not self.api_key:
            self.logger.warning("No Finnhub API key configured")

    def _cache_key(self, operation: str, **kwargs) -> str:
        """Generate cache key."""
        from broker_agents.data.cache import generate_cache_key
        return generate_cache_key(f"finnhub:{operation}", **kwargs)

    async def _request(self, endpoint: str, params: Optional[dict] = None) -> dict:
        """Make an API request to Finnhub."""
        if not self.api_key:
            self.logger.error("No API key configured")
            return {}

        await self.rate_limiter.acquire()

        url = f"{self.BASE_URL}/{endpoint}"
        params = params or {}
        params["token"] = self.api_key

        async with httpx.AsyncClient() as client:
            try:
                response = await client.get(url, params=params, timeout=30.0)
                response.raise_for_status()
                return response.json()
            except httpx.HTTPError as e:
                self.logger.error("API request error", endpoint=endpoint, error=str(e))
                return {}

    async def get_ipo_calendar(
        self,
        from_date: Optional[datetime] = None,
        to_date: Optional[datetime] = None,
    ) -> list[dict]:
        """
        Get IPO calendar.

        Args:
            from_date: Start date (default: 30 days ago)
            to_date: End date (default: 30 days from now)

        Returns:
            List of IPO records
        """
        if from_date is None:
            from_date = datetime.now() - timedelta(days=30)
        if to_date is None:
            to_date = datetime.now() + timedelta(days=30)

        from_str = from_date.strftime("%Y-%m-%d")
        to_str = to_date.strftime("%Y-%m-%d")

        # Check cache
        cache_key = self._cache_key("ipo_calendar", from_date=from_str, to_date=to_str)
        cached = await self.cache.get(cache_key, "ipo_calendar")
        if cached is not None:
            return cached

        # If no API key, use fallback data source
        if not self.api_key:
            self.logger.info("Using fallback IPO data source")
            normalized = await self._get_fallback_ipo_calendar(from_date, to_date)
            if normalized:
                await self.cache.set(cache_key, normalized, "ipo_calendar")
            return normalized

        # Fetch from API
        data = await self._request("calendar/ipo", {"from": from_str, "to": to_str})

        ipos = data.get("ipoCalendar", [])

        # Normalize data
        normalized = []
        for ipo in ipos:
            normalized.append({
                "symbol": ipo.get("symbol", ""),
                "company_name": ipo.get("name", ""),
                "exchange": ipo.get("exchange"),
                "ipo_date": ipo.get("date"),
                "price_range_low": ipo.get("price", {}).get("low") if isinstance(ipo.get("price"), dict) else None,
                "price_range_high": ipo.get("price", {}).get("high") if isinstance(ipo.get("price"), dict) else None,
                "shares_offered": ipo.get("numberOfShares"),
                "status": ipo.get("status", "upcoming"),
            })

        # Cache the result
        await self.cache.set(cache_key, normalized, "ipo_calendar")

        return normalized

    async def _get_fallback_ipo_calendar(
        self,
        from_date: datetime,
        to_date: datetime,
    ) -> list[dict]:
        """
        Get IPO calendar from free public sources.
        Tries multiple sources: stockanalysis.com, NASDAQ, Yahoo Finance.
        Returns empty list if no real data is available (no fake data).
        """
        import re
        import json

        ipos = []

        # Source 1: Try stockanalysis.com
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    "https://stockanalysis.com/ipos/calendar/",
                    headers={
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
                    },
                    timeout=15.0,
                    follow_redirects=True,
                )

                if response.status_code == 200:
                    html = response.text
                    json_match = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', html, re.DOTALL)
                    if json_match:
                        page_data = json.loads(json_match.group(1))
                        props = page_data.get("props", {}).get("pageProps", {})
                        ipo_data = props.get("data", {}).get("data", [])

                        for item in ipo_data:
                            ipo_date_str = item.get("d") or item.get("date")
                            if not ipo_date_str:
                                continue

                            try:
                                ipo_date = datetime.strptime(ipo_date_str, "%Y-%m-%d")
                            except ValueError:
                                continue

                            if not (from_date.replace(tzinfo=None) <= ipo_date <= to_date.replace(tzinfo=None)):
                                continue

                            price_str = item.get("p") or item.get("price") or ""
                            price_low, price_high = self._parse_price_range(price_str)
                            shares = self._parse_shares(item.get("sh") or item.get("shares") or "")

                            ipos.append({
                                "symbol": item.get("s") or item.get("symbol") or "",
                                "company_name": item.get("n") or item.get("name") or "",
                                "exchange": item.get("e") or item.get("exchange") or "",
                                "ipo_date": ipo_date_str,
                                "price_range_low": price_low,
                                "price_range_high": price_high,
                                "shares_offered": shares,
                                "status": "upcoming" if ipo_date >= datetime.now() else "completed",
                                "source": "stockanalysis",
                            })

                        if ipos:
                            self.logger.info("Fetched IPO calendar from stockanalysis", count=len(ipos))
                            return ipos

        except Exception as e:
            self.logger.warning("stockanalysis.com fetch failed", error=str(e))

        # Source 2: Try NASDAQ IPO calendar API
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    "https://api.nasdaq.com/api/ipo/calendar",
                    headers={
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                        "Accept": "application/json",
                    },
                    timeout=15.0,
                )

                if response.status_code == 200:
                    data = response.json()
                    now = datetime.now()

                    # Parse IPOs from different sections
                    for section in ["priced", "upcoming", "filed"]:
                        section_data = data.get("data", {}).get(section, {})
                        rows = section_data.get("rows", []) if isinstance(section_data, dict) else []

                        for row in rows:
                            # Get the appropriate date field based on section
                            if section == "priced":
                                ipo_date_str = row.get("pricedDate")
                            elif section == "upcoming":
                                ipo_date_str = row.get("expectedPriceDate")
                            else:  # filed
                                ipo_date_str = row.get("filedDate")

                            if not ipo_date_str:
                                continue

                            try:
                                # NASDAQ uses M/DD/YYYY or MM/DD/YYYY format
                                ipo_date = datetime.strptime(ipo_date_str, "%m/%d/%Y")
                            except ValueError:
                                try:
                                    # Try single digit month
                                    ipo_date = datetime.strptime(ipo_date_str, "%-m/%d/%Y")
                                except ValueError:
                                    try:
                                        ipo_date = datetime.strptime(ipo_date_str, "%Y-%m-%d")
                                    except ValueError:
                                        self.logger.debug(f"Could not parse date: {ipo_date_str}")
                                        continue

                            # For priced IPOs, include recent ones (within last 7 days)
                            # For filed/upcoming, include within date range
                            if section == "priced":
                                days_ago = (now - ipo_date).days
                                if days_ago > 7:  # Only show recently priced
                                    continue
                            else:
                                if not (from_date.replace(tzinfo=None) <= ipo_date <= to_date.replace(tzinfo=None)):
                                    continue

                            price_str = row.get("proposedSharePrice") or row.get("sharePrice") or ""
                            price_low, price_high = self._parse_price_range(price_str)
                            shares = self._parse_shares(row.get("sharesOffered") or "")

                            # Parse dollar value if shares not available
                            if not shares:
                                dollar_value = row.get("dollarValueOfSharesOffered", "")
                                if dollar_value and price_high:
                                    try:
                                        value = float(dollar_value.replace("$", "").replace(",", ""))
                                        shares = int(value / price_high)
                                    except (ValueError, ZeroDivisionError):
                                        pass

                            ipos.append({
                                "symbol": row.get("proposedTickerSymbol") or row.get("symbol") or "",
                                "company_name": row.get("companyName") or "",
                                "exchange": (row.get("proposedExchange") or "NASDAQ").replace(" Global", "").replace(" Capital", ""),
                                "ipo_date": ipo_date.strftime("%Y-%m-%d"),
                                "price_range_low": price_low,
                                "price_range_high": price_high,
                                "shares_offered": shares,
                                "status": section,
                                "source": "nasdaq",
                                "deal_status": row.get("dealStatus"),
                            })

                    if ipos:
                        self.logger.info("Fetched IPO calendar from NASDAQ", count=len(ipos))
                        return ipos

        except Exception as e:
            self.logger.warning("NASDAQ API fetch failed", error=str(e))

        # Source 3: Try Yahoo Finance IPO calendar
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    "https://finance.yahoo.com/calendar/ipo",
                    headers={
                        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                    },
                    timeout=15.0,
                    follow_redirects=True,
                )

                if response.status_code == 200:
                    html = response.text
                    # Try to find embedded JSON data
                    json_match = re.search(r'root\.App\.main\s*=\s*(\{.*?\});', html, re.DOTALL)
                    if json_match:
                        page_data = json.loads(json_match.group(1))
                        # Parse Yahoo Finance structure (varies by page version)
                        stores = page_data.get("context", {}).get("dispatcher", {}).get("stores", {})
                        calendar_data = stores.get("ScreenerResultsStore", {}).get("results", [])

                        for item in calendar_data:
                            ipo_date_str = item.get("ipoDate")
                            if not ipo_date_str:
                                continue

                            try:
                                ipo_date = datetime.strptime(ipo_date_str, "%Y-%m-%d")
                            except ValueError:
                                continue

                            if not (from_date.replace(tzinfo=None) <= ipo_date <= to_date.replace(tzinfo=None)):
                                continue

                            ipos.append({
                                "symbol": item.get("symbol") or "",
                                "company_name": item.get("companyName") or item.get("shortName") or "",
                                "exchange": item.get("exchange") or "",
                                "ipo_date": ipo_date_str,
                                "price_range_low": item.get("priceLow"),
                                "price_range_high": item.get("priceHigh"),
                                "shares_offered": item.get("shares"),
                                "status": "upcoming",
                                "source": "yahoo",
                            })

                        if ipos:
                            self.logger.info("Fetched IPO calendar from Yahoo Finance", count=len(ipos))
                            return ipos

        except Exception as e:
            self.logger.warning("Yahoo Finance fetch failed", error=str(e))

        # No data found from any source
        self.logger.warning("No IPO data available from any free source")
        return []

    def _parse_price_range(self, price_str: str) -> tuple[float | None, float | None]:
        """Parse price range string like '$10-$15' or '$12'."""
        if not price_str:
            return None, None

        price_str = str(price_str).replace("$", "").replace(",", "").strip()

        if "-" in price_str:
            try:
                parts = price_str.split("-")
                return float(parts[0].strip()), float(parts[1].strip())
            except (ValueError, IndexError):
                return None, None
        else:
            try:
                price = float(price_str)
                return price, price
            except ValueError:
                return None, None

    def _parse_shares(self, shares_str: str) -> int | None:
        """Parse shares string like '10M', '5.5M', '100K', or '1,000,000'."""
        if not shares_str:
            return None

        try:
            shares_clean = str(shares_str).replace(",", "").upper().strip()
            if "M" in shares_clean:
                return int(float(shares_clean.replace("M", "")) * 1_000_000)
            elif "K" in shares_clean:
                return int(float(shares_clean.replace("K", "")) * 1_000)
            else:
                return int(float(shares_clean))
        except ValueError:
            return None

    async def get_company_news(
        self,
        symbol: str,
        from_date: Optional[datetime] = None,
        to_date: Optional[datetime] = None,
    ) -> list[dict]:
        """
        Get company news.

        Args:
            symbol: Stock symbol
            from_date: Start date (default: 7 days ago)
            to_date: End date (default: now)

        Returns:
            List of news articles
        """
        if from_date is None:
            from_date = datetime.now() - timedelta(days=7)
        if to_date is None:
            to_date = datetime.now()

        from_str = from_date.strftime("%Y-%m-%d")
        to_str = to_date.strftime("%Y-%m-%d")

        # Check cache
        cache_key = self._cache_key(
            "company_news", symbol=symbol, from_date=from_str, to_date=to_str
        )
        cached = await self.cache.get(cache_key, "news")
        if cached is not None:
            return cached

        # Fetch from API
        news = await self._request(
            "company-news",
            {"symbol": symbol, "from": from_str, "to": to_str}
        )

        if not isinstance(news, list):
            news = []

        # Normalize data
        normalized = []
        for article in news:
            normalized.append({
                "symbol": symbol,
                "headline": article.get("headline", ""),
                "summary": article.get("summary", ""),
                "source": article.get("source", ""),
                "url": article.get("url", ""),
                "datetime": datetime.fromtimestamp(article.get("datetime", 0)).isoformat()
                if article.get("datetime") else None,
                "category": article.get("category", ""),
                "related": article.get("related", ""),
            })

        # Cache the result
        await self.cache.set(cache_key, normalized, "news")

        return normalized

    async def get_market_news(self, category: str = "general") -> list[dict]:
        """
        Get general market news.

        Args:
            category: News category (general, forex, crypto, merger)

        Returns:
            List of news articles
        """
        # Check cache
        cache_key = self._cache_key("market_news", category=category)
        cached = await self.cache.get(cache_key, "news")
        if cached is not None:
            return cached

        # Fetch from API
        news = await self._request("news", {"category": category})

        if not isinstance(news, list):
            news = []

        # Normalize data
        normalized = []
        for article in news:
            normalized.append({
                "headline": article.get("headline", ""),
                "summary": article.get("summary", ""),
                "source": article.get("source", ""),
                "url": article.get("url", ""),
                "datetime": datetime.fromtimestamp(article.get("datetime", 0)).isoformat()
                if article.get("datetime") else None,
                "category": article.get("category", category),
                "related": article.get("related", ""),
            })

        # Cache the result
        await self.cache.set(cache_key, normalized, "news")

        return normalized

    async def get_basic_financials(self, symbol: str) -> dict:
        """
        Get basic financials for a company.

        Args:
            symbol: Stock symbol

        Returns:
            Dictionary of financial metrics
        """
        # Check cache
        cache_key = self._cache_key("basic_financials", symbol=symbol)
        cached = await self.cache.get(cache_key, "company_info")
        if cached is not None:
            return cached

        # Fetch from API
        data = await self._request("stock/metric", {"symbol": symbol, "metric": "all"})

        metrics = data.get("metric", {})

        # Cache the result
        await self.cache.set(cache_key, metrics, "company_info")

        return metrics

    async def get_recommendation_trends(self, symbol: str) -> list[dict]:
        """
        Get analyst recommendation trends.

        Args:
            symbol: Stock symbol

        Returns:
            List of recommendation data
        """
        # Check cache
        cache_key = self._cache_key("recommendations", symbol=symbol)
        cached = await self.cache.get(cache_key, "company_info")
        if cached is not None:
            return cached

        # Fetch from API
        data = await self._request("stock/recommendation", {"symbol": symbol})

        if not isinstance(data, list):
            data = []

        # Cache the result
        await self.cache.set(cache_key, data, "company_info")

        return data


# Singleton instance
_finnhub_source: Optional[FinnhubSource] = None


def get_finnhub_source() -> FinnhubSource:
    """Get the singleton Finnhub source instance."""
    global _finnhub_source
    if _finnhub_source is None:
        _finnhub_source = FinnhubSource()
    return _finnhub_source
