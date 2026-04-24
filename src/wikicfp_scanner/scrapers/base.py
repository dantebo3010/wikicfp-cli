"""Base scraper with rate limiting and caching."""

import asyncio
import logging

import httpx
from aiolimiter import AsyncLimiter
from bs4 import BeautifulSoup
from typing_extensions import Self

from ..cache.file_cache import FileCache
from ..config import ScraperConfig

logger = logging.getLogger(__name__)


class BaseScraper:
    """Base class for all scrapers with rate limiting and caching."""

    def __init__(self, config: ScraperConfig, cache: FileCache | None = None) -> None:
        self.config = config
        self.cache = cache
        # Rate limiter: 1 request per rate_limit_seconds
        self._rate_limiter = AsyncLimiter(1, config.rate_limit_seconds)
        self._client: httpx.AsyncClient | None = None

    async def __aenter__(self) -> Self:
        self._client = httpx.AsyncClient(
            timeout=self.config.timeout_seconds,
            headers={"User-Agent": self.config.user_agent},
            follow_redirects=True,
        )
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: object | None,
    ) -> None:
        if self._client:
            await self._client.aclose()

    def _validate_url(self, url: str) -> bool:
        """Validate that a URL uses a safe scheme.

        Args:
            url: URL to validate.

        Returns:
            True if the URL is safe to fetch, False otherwise.
        """
        if not url.startswith(("http://", "https://")):
            logger.warning("Rejected unsafe URL scheme: %s", url)
            return False
        return True

    async def fetch_page(
        self,
        url: str,
        use_cache: bool = True,
        cache_type: str = "default",
    ) -> str | None:
        """Fetch a page with rate limiting, retries, and caching.

        Args:
            url: URL to fetch
            use_cache: Whether to use cache
            cache_type: Type of cache for TTL determination

        Returns:
            Page content as string, or None on failure
        """
        if not self._validate_url(url):
            return None

        # Check cache first
        if use_cache and self.cache:
            cached = self.cache.get(url, cache_type)
            if cached:
                logger.debug("Cache hit for %s (%s)", url, cache_type)
                return cached

        last_error: httpx.HTTPError | None = None
        for attempt in range(self.config.max_retries):
            try:
                async with self._rate_limiter:
                    if self._client is None:
                        logger.error("HTTP client not initialized")
                        return None
                    response = await self._client.get(url)
                    response.raise_for_status()
                    content = response.text

                    if use_cache and self.cache:
                        self.cache.set(url, content, cache_type)
                        logger.debug("Cached %s (%s)", url, cache_type)

                    return content

            except httpx.HTTPError as e:
                last_error = e
                logger.warning(
                    "HTTP error fetching %s (attempt %d/%d): %s",
                    url,
                    attempt + 1,
                    self.config.max_retries,
                    e,
                )
                if attempt < self.config.max_retries - 1:
                    await asyncio.sleep(self.config.retry_backoff**attempt)

        if last_error:
            logger.error(
                "Failed to fetch %s after %d attempts: %s",
                url,
                self.config.max_retries,
                last_error,
            )
            return None

        return None

    def parse_html(self, content: str) -> BeautifulSoup:
        """Parse HTML content using lxml for speed."""
        return BeautifulSoup(content, "lxml")
