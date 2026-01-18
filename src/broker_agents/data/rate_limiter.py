"""Rate limiting for API requests."""

import asyncio
from collections import deque
from datetime import datetime, timedelta
from typing import Optional

import structlog

logger = structlog.get_logger()


class RateLimitExceeded(Exception):
    """Raised when rate limit is exceeded."""

    pass


class RateLimiter:
    """Rate limiter for API requests with minute and daily limits."""

    def __init__(
        self,
        name: str,
        requests_per_minute: Optional[int] = None,
        requests_per_day: Optional[int] = None,
        min_delay_seconds: float = 0.0,
    ):
        self.name = name
        self.requests_per_minute = requests_per_minute
        self.requests_per_day = requests_per_day
        self.min_delay = min_delay_seconds

        self._minute_window: deque[datetime] = deque()
        self._daily_count: int = 0
        self._daily_reset: datetime = datetime.now()
        self._last_request: Optional[datetime] = None
        self._lock = asyncio.Lock()

        self.logger = logger.bind(rate_limiter=name)

    async def acquire(self) -> None:
        """Acquire permission to make a request, waiting if necessary."""
        async with self._lock:
            now = datetime.now()

            # Reset daily counter if new day
            if now.date() > self._daily_reset.date():
                self._daily_count = 0
                self._daily_reset = now
                self.logger.debug("Daily counter reset")

            # Check daily limit
            if self.requests_per_day and self._daily_count >= self.requests_per_day:
                raise RateLimitExceeded(
                    f"Daily rate limit exceeded ({self.requests_per_day} requests)"
                )

            # Check minute window
            if self.requests_per_minute:
                cutoff = now - timedelta(minutes=1)

                # Remove old entries
                while self._minute_window and self._minute_window[0] < cutoff:
                    self._minute_window.popleft()

                # Wait if at limit
                if len(self._minute_window) >= self.requests_per_minute:
                    wait_time = (
                        self._minute_window[0] + timedelta(minutes=1) - now
                    ).total_seconds()
                    if wait_time > 0:
                        self.logger.debug("Rate limit wait", wait_seconds=wait_time)
                        await asyncio.sleep(wait_time)
                        now = datetime.now()

            # Apply minimum delay
            if self.min_delay > 0 and self._last_request:
                elapsed = (now - self._last_request).total_seconds()
                if elapsed < self.min_delay:
                    await asyncio.sleep(self.min_delay - elapsed)
                    now = datetime.now()

            # Record this request
            self._minute_window.append(now)
            self._daily_count += 1
            self._last_request = now

    @property
    def daily_remaining(self) -> Optional[int]:
        """Get remaining daily requests."""
        if self.requests_per_day is None:
            return None
        return max(0, self.requests_per_day - self._daily_count)

    @property
    def minute_remaining(self) -> Optional[int]:
        """Get remaining requests in current minute window."""
        if self.requests_per_minute is None:
            return None

        now = datetime.now()
        cutoff = now - timedelta(minutes=1)

        # Count recent requests
        recent = sum(1 for t in self._minute_window if t >= cutoff)
        return max(0, self.requests_per_minute - recent)

    def stats(self) -> dict:
        """Get rate limiter statistics."""
        return {
            "name": self.name,
            "daily_limit": self.requests_per_day,
            "daily_remaining": self.daily_remaining,
            "minute_limit": self.requests_per_minute,
            "minute_remaining": self.minute_remaining,
            "min_delay": self.min_delay,
        }


# Pre-configured rate limiters for data sources
_rate_limiters: dict[str, RateLimiter] = {}


def get_rate_limiter(source: str) -> RateLimiter:
    """Get or create a rate limiter for a data source."""
    from broker_agents.config import get_settings

    if source not in _rate_limiters:
        settings = get_settings()

        if source == "yfinance":
            _rate_limiters[source] = RateLimiter(
                name="yfinance",
                min_delay_seconds=settings.yfinance_delay_seconds,
            )
        elif source == "alpha_vantage":
            _rate_limiters[source] = RateLimiter(
                name="alpha_vantage",
                requests_per_minute=5,
                requests_per_day=settings.alpha_vantage_daily_limit,
            )
        elif source == "finnhub":
            _rate_limiters[source] = RateLimiter(
                name="finnhub",
                requests_per_minute=settings.finnhub_requests_per_minute,
            )
        else:
            _rate_limiters[source] = RateLimiter(name=source)

    return _rate_limiters[source]
