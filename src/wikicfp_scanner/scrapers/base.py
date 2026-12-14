"""Base scraper with per-host rate limiting, retries and caching."""

from __future__ import annotations

import asyncio
import email.utils
import logging
import random
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urlparse

import httpx
from bs4 import BeautifulSoup
from typing_extensions import Self

from ..cache.file_cache import FileCache
from ..config import ScraperConfig

logger = logging.getLogger(__name__)

# Statuses worth retrying: rate limiting and transient upstream failures.
RETRYABLE_STATUSES = frozenset({429, 500, 502, 503, 504})

# Content types we parse. Anything else (PDF guidelines, images) is skipped.
_TEXT_CONTENT_TYPES = ("text/html", "application/xhtml+xml", "text/plain", "text/xml")


@dataclass
class FetchFailure:
    """Why the most recent fetch returned None."""

    url: str
    kind: str  # "not_found" | "rate_limited" | "network" | "http" | "unsupported"
    message: str
    status: int | None = None


class HostRateLimiter:
    """Enforce a minimum interval between requests to the same host.

    State is process-wide (shared by every scraper instance), so opening a new
    scraper does not reset the clock. Slots are reserved without awaiting in
    between, which keeps it correct for concurrent tasks on one event loop.
    """

    _next_allowed: dict[str, float] = {}

    def __init__(self, interval_seconds: float) -> None:
        self.interval = max(0.0, interval_seconds)

    def reserve(self, host: str) -> float:
        """Reserve the next slot for ``host`` and return how long to wait for it."""
        now = time.monotonic()
        slot = max(now, self._next_allowed.get(host, 0.0))
        self._next_allowed[host] = slot + self.interval
        return slot - now

    def push_back(self, host: str, seconds: float) -> None:
        """Delay every future request to ``host`` (used for Retry-After)."""
        target = time.monotonic() + seconds
        if self._next_allowed.get(host, 0.0) < target:
            self._next_allowed[host] = target

    async def wait(self, host: str) -> None:
        delay = self.reserve(host)
        if delay > 0:
            logger.debug("Rate limit: waiting %.2fs before requesting %s", delay, host)
            await asyncio.sleep(delay)

    @classmethod
    def reset(cls) -> None:
        """Forget all reservations (for tests)."""
        cls._next_allowed.clear()


def parse_retry_after(value: str | None) -> float | None:
    """Parse a Retry-After header (delta-seconds or HTTP-date) into seconds."""
    if not value:
        return None
    value = value.strip()
    try:
        return max(0.0, float(value))
    except ValueError:
        pass
    try:
        when = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return max(0.0, (when - datetime.now(timezone.utc)).total_seconds())


class BaseScraper:
    """Base class for all scrapers with rate limiting, retries and caching."""

    def __init__(self, config: ScraperConfig, cache: FileCache | None = None) -> None:
        self.config = config
        self.cache = cache
        self._rate_limiter = HostRateLimiter(config.rate_limit_seconds)
        self._client: httpx.AsyncClient | None = None
        self.last_failure: FetchFailure | None = None

    async def __aenter__(self) -> Self:
        self._client = httpx.AsyncClient(
            timeout=httpx.Timeout(
                self.config.timeout_seconds, connect=self.config.connect_timeout_seconds
            ),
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
        """Validate that a URL uses a safe scheme and has a host."""
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            logger.warning("Rejected unsafe URL: %s", url)
            return False
        return True

    def _backoff_delay(self, attempt: int) -> float:
        """Exponential backoff with jitter for the given 0-based attempt."""
        base = self.config.retry_backoff * (2**attempt)
        delay: float = base + random.uniform(0, base / 2)
        return min(delay, self.config.max_retry_wait_seconds)

    def _fail(self, url: str, kind: str, message: str, status: int | None = None) -> None:
        self.last_failure = FetchFailure(url=url, kind=kind, message=message, status=status)

    async def fetch_page(
        self,
        url: str,
        use_cache: bool = True,
        cache_type: str = "default",
    ) -> str | None:
        """Fetch a page with rate limiting, retries, and caching.

        Retries (up to ``max_retries`` attempts in total) on 429/5xx responses
        and on connection errors/timeouts, honouring ``Retry-After``. Other
        4xx responses are not retried. On failure ``last_failure`` says why.

        Returns:
            Page content as string, or None on failure.
        """
        self.last_failure = None
        if not self._validate_url(url):
            self._fail(url, "unsupported", "unsupported URL scheme")
            return None

        if use_cache and self.cache:
            cached = self.cache.get(url, cache_type)
            if cached is not None:
                logger.debug("Cache hit for %s (%s)", url, cache_type)
                return cached

        if self._client is None:
            raise RuntimeError("Scraper used outside 'async with'")

        host = urlparse(url).netloc.lower()
        attempts = max(1, self.config.max_retries)

        for attempt in range(attempts):
            await self._rate_limiter.wait(host)
            retry_after: float | None = None
            try:
                response = await self._client.get(url)
            except httpx.TransportError as e:
                # Connection errors and timeouts.
                self._fail(url, "network", f"{type(e).__name__}: {e}")
            else:
                status = response.status_code
                if status < 400:
                    content_type = response.headers.get("content-type", "text/html").lower()
                    if not content_type.startswith(_TEXT_CONTENT_TYPES):
                        self._fail(url, "unsupported", f"content type {content_type}")
                        logger.info("Skipping %s: content type %s", url, content_type)
                        return None
                    content = response.text
                    if use_cache and self.cache:
                        self.cache.set(url, content, cache_type)
                    return content

                if status == 429:
                    self._fail(url, "rate_limited", "HTTP 429 Too Many Requests", status)
                elif status == 404 or status == 410:
                    self._fail(url, "not_found", f"HTTP {status}", status)
                else:
                    self._fail(url, "http", f"HTTP {status}", status)

                if status not in RETRYABLE_STATUSES:
                    logger.warning("HTTP %d for %s (not retried)", status, url)
                    return None
                retry_after = parse_retry_after(response.headers.get("retry-after"))

            if attempt == attempts - 1:
                break

            delay = self._backoff_delay(attempt)
            if retry_after is not None:
                delay = min(max(delay, retry_after), self.config.max_retry_wait_seconds)
                self._rate_limiter.push_back(host, delay)
            assert self.last_failure is not None
            logger.warning(
                "Fetching %s failed (%s), attempt %d/%d; retrying in %.1fs",
                url,
                self.last_failure.message,
                attempt + 1,
                attempts,
                delay,
            )
            await asyncio.sleep(delay)

        if self.last_failure:
            logger.error(
                "Giving up on %s after %d attempts: %s", url, attempts, self.last_failure.message
            )
        return None

    def parse_html(self, content: str) -> BeautifulSoup:
        """Parse HTML content using lxml."""
        return BeautifulSoup(content, "lxml")
