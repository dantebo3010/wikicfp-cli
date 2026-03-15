"""File-based caching using diskcache."""

import hashlib
from typing import Optional

from diskcache import Cache

from ..config import CacheConfig


class FileCache:
    """File-based cache using diskcache library."""

    def __init__(self, config: CacheConfig):
        self.config = config
        self.config.cache_dir.mkdir(parents=True, exist_ok=True)
        self._cache = Cache(str(self.config.cache_dir))

    def _make_key(self, url: str) -> str:
        """Create a cache key from URL."""
        return hashlib.sha256(url.encode()).hexdigest()

    def get(self, url: str, cache_type: str = "default") -> Optional[str]:
        """Get cached content for a URL.

        Args:
            url: The URL to look up
            cache_type: Type of cache (conference, cfp, website, formatting)

        Returns:
            Cached content if found and not expired, None otherwise
        """
        key = f"{cache_type}:{self._make_key(url)}"
        return self._cache.get(key)

    def set(self, url: str, content: str, cache_type: str = "default") -> None:
        """Cache content for a URL.

        Args:
            url: The URL to cache
            content: The content to cache
            cache_type: Type of cache to determine TTL
        """
        key = f"{cache_type}:{self._make_key(url)}"

        # Determine TTL based on cache type
        ttl_hours = {
            "conference": self.config.conference_ttl_hours,
            "cfp": self.config.cfp_ttl_hours,
            "website": self.config.website_ttl_hours,
            "formatting": self.config.formatting_ttl_hours,
            "default": self.config.cfp_ttl_hours,
        }.get(cache_type, self.config.cfp_ttl_hours)

        ttl_seconds = ttl_hours * 3600
        self._cache.set(key, content, expire=ttl_seconds)

    def get_json(self, key: str, cache_type: str = "default") -> Optional[dict]:
        """Get cached JSON data."""
        full_key = f"{cache_type}:{key}"
        return self._cache.get(full_key)

    def set_json(self, key: str, data: dict, cache_type: str = "default") -> None:
        """Cache JSON data."""
        full_key = f"{cache_type}:{key}"
        ttl_hours = {
            "conference": self.config.conference_ttl_hours,
            "cfp": self.config.cfp_ttl_hours,
            "website": self.config.website_ttl_hours,
            "formatting": self.config.formatting_ttl_hours,
            "default": self.config.cfp_ttl_hours,
        }.get(cache_type, self.config.cfp_ttl_hours)
        ttl_seconds = ttl_hours * 3600
        self._cache.set(full_key, data, expire=ttl_seconds)

    def clear(self) -> None:
        """Clear all cached data."""
        self._cache.clear()

    def close(self) -> None:
        """Close the cache."""
        self._cache.close()
