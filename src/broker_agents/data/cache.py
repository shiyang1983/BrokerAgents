"""Caching layer for data persistence."""

import hashlib
import json
from datetime import datetime, timedelta
from typing import Any, Optional

import structlog

logger = structlog.get_logger()


# TTL configuration for different data types (in seconds)
CACHE_TTL = {
    "historical_daily": 86400,      # 24 hours
    "historical_intraday": 300,     # 5 minutes
    "quote": 60,                    # 1 minute
    "company_info": 604800,         # 1 week
    "ipo_calendar": 3600,           # 1 hour
    "news": 1800,                   # 30 minutes
    "sentiment": 3600,              # 1 hour
    "technical_indicators": 300,    # 5 minutes
    "top_movers": 300,              # 5 minutes
}


def generate_cache_key(prefix: str, **kwargs) -> str:
    """Generate a cache key from prefix and parameters."""
    # Sort kwargs for consistent ordering
    sorted_items = sorted(kwargs.items())
    key_string = f"{prefix}:{json.dumps(sorted_items)}"
    return hashlib.md5(key_string.encode()).hexdigest()


class MemoryCache:
    """In-memory cache with TTL support."""

    def __init__(self, max_size: int = 1000):
        self._cache: dict[str, dict[str, Any]] = {}
        self._max_size = max_size

    def get(self, key: str) -> Optional[Any]:
        """Get a value from cache."""
        if key not in self._cache:
            return None

        entry = self._cache[key]
        if datetime.now() > entry["expires"]:
            del self._cache[key]
            return None

        return entry["data"]

    def set(self, key: str, data: Any, ttl_seconds: int) -> None:
        """Set a value in cache with TTL."""
        # Evict old entries if at max size
        if len(self._cache) >= self._max_size:
            self._evict_expired()

        self._cache[key] = {
            "data": data,
            "expires": datetime.now() + timedelta(seconds=ttl_seconds),
        }

    def delete(self, key: str) -> bool:
        """Delete a key from cache."""
        if key in self._cache:
            del self._cache[key]
            return True
        return False

    def clear(self) -> None:
        """Clear all cache entries."""
        self._cache.clear()

    def _evict_expired(self) -> int:
        """Remove expired entries and return count."""
        now = datetime.now()
        expired_keys = [
            k for k, v in self._cache.items() if now > v["expires"]
        ]
        for key in expired_keys:
            del self._cache[key]
        return len(expired_keys)

    @property
    def size(self) -> int:
        """Get current cache size."""
        return len(self._cache)


class DataCache:
    """Multi-tier caching with memory and optional database persistence."""

    def __init__(self, db_session=None):
        self._memory = MemoryCache()
        self._db = db_session
        self.logger = logger.bind(component="cache")

    async def get(self, key: str, data_type: str) -> Optional[Any]:
        """Get data from cache, checking memory first."""
        # Check memory cache
        data = self._memory.get(key)
        if data is not None:
            self.logger.debug("Cache hit (memory)", key=key[:16])
            return data

        # Check database cache if available
        if self._db is not None:
            try:
                from broker_agents.models.database import CacheEntry
                from sqlalchemy import select

                async with self._db() as session:
                    result = await session.execute(
                        select(CacheEntry).where(CacheEntry.key == key)
                    )
                    entry = result.scalar_one_or_none()

                    if entry and datetime.now() < entry.expires_at:
                        # Populate memory cache
                        ttl = int((entry.expires_at - datetime.now()).total_seconds())
                        self._memory.set(key, entry.data, ttl)
                        self.logger.debug("Cache hit (db)", key=key[:16])
                        return entry.data
            except Exception as e:
                self.logger.warning("DB cache error", error=str(e))

        self.logger.debug("Cache miss", key=key[:16])
        return None

    async def set(self, key: str, data: Any, data_type: str) -> None:
        """Store data in cache."""
        ttl = CACHE_TTL.get(data_type, 3600)
        expires = datetime.now() + timedelta(seconds=ttl)

        # Store in memory
        self._memory.set(key, data, ttl)

        # Store in database if available
        if self._db is not None:
            try:
                from broker_agents.models.database import CacheEntry
                from sqlalchemy import delete

                async with self._db() as session:
                    # Delete existing entry
                    await session.execute(
                        delete(CacheEntry).where(CacheEntry.key == key)
                    )

                    # Insert new entry
                    entry = CacheEntry(
                        key=key,
                        data=data,
                        data_type=data_type,
                        expires_at=expires,
                    )
                    session.add(entry)
                    await session.commit()
            except Exception as e:
                self.logger.warning("DB cache write error", error=str(e))

        self.logger.debug("Cache set", key=key[:16], data_type=data_type, ttl=ttl)

    async def delete(self, key: str) -> bool:
        """Delete from cache."""
        deleted = self._memory.delete(key)

        if self._db is not None:
            try:
                from broker_agents.models.database import CacheEntry
                from sqlalchemy import delete

                async with self._db() as session:
                    await session.execute(
                        delete(CacheEntry).where(CacheEntry.key == key)
                    )
                    await session.commit()
                    deleted = True
            except Exception as e:
                self.logger.warning("DB cache delete error", error=str(e))

        return deleted

    async def clear_expired(self) -> int:
        """Clear expired entries from database cache."""
        count = self._memory._evict_expired()

        if self._db is not None:
            try:
                from broker_agents.models.database import CacheEntry
                from sqlalchemy import delete

                async with self._db() as session:
                    result = await session.execute(
                        delete(CacheEntry).where(
                            CacheEntry.expires_at < datetime.now()
                        )
                    )
                    await session.commit()
                    count += result.rowcount
            except Exception as e:
                self.logger.warning("DB cache clear error", error=str(e))

        return count


# Global cache instance
_cache: Optional[DataCache] = None


def get_cache() -> DataCache:
    """Get the global cache instance."""
    global _cache
    if _cache is None:
        _cache = DataCache()
    return _cache


async def init_cache(db_session_factory=None) -> DataCache:
    """Initialize cache with optional database backend."""
    global _cache
    _cache = DataCache(db_session=db_session_factory)
    return _cache
