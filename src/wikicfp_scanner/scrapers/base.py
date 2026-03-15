"""Base scraper with rate limiting and caching."""

import asyncio
from typing import Optional

import httpx
from aiolimiter import AsyncLimiter
from bs4 import BeautifulSoup

from ..cache.file_cache import FileCache
from ..config import ScraperConfig


class BaseScraper:
    """Base class for all scrapers with rate limiting and caching."""

    def __init__(self, config: ScraperConfig, cache: Optional[FileCache] = None):
        self.config = config
        self.cache = cache
        # Rate limiter: 1 request per rate_limit_seconds
        self._rate_limiter = AsyncLimiter(1, config.rate_limit_seconds)
        self._client: Optional[httpx.AsyncClient] = None

    async def __aenter__(self):
        self._client = httpx.AsyncClient(
            timeout=self.config.timeout_seconds,
            headers={"User-Agent": self.config.user_agent},
            follow_redirects=True,
        )
        return self

    async def __aexit__(self, *args):
        if self._client:
            await self._client.aclose()

    async def fetch_page(
        self,
        url: str,
        use_cache: bool = True,
        cache_type: str = "default",
    ) -> Optional[str]:
        """Fetch a page with rate limiting, retries, and caching.

        Args:
            url: URL to fetch
            use_cache: Whether to use cache
            cache_type: Type of cache for TTL determination

        Returns:
            Page content as string, or None on failure
        """
        # Check cache first
        if use_cache and self.cache:
            cached = self.cache.get(url, cache_type)
            if cached:
                return cached

        last_error = None
        for attempt in range(self.config.max_retries):
            try:
                async with self._rate_limiter:
                    response = await self._client.get(url)
                    response.raise_for_status()
                    content = response.text

                    if use_cache and self.cache:
                        self.cache.set(url, content, cache_type)

                    return content

            except httpx.HTTPError as e:
                last_error = e
                if attempt < self.config.max_retries - 1:
                    await asyncio.sleep(self.config.retry_backoff ** attempt)

        if last_error:
            # Log error but don't crash - return None to skip this URL
            return None

        return None

    def parse_html(self, content: str) -> BeautifulSoup:
        """Parse HTML content using lxml for speed."""
        return BeautifulSoup(content, "lxml")
