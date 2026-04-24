"""Tests for base scraper."""

import pytest
import respx

from wikicfp_scanner.cache.file_cache import FileCache
from wikicfp_scanner.config import CacheConfig, ScraperConfig
from wikicfp_scanner.scrapers.base import BaseScraper


class TestBaseScraper:
    @pytest.fixture
    def scraper(self, tmp_path) -> BaseScraper:
        config = ScraperConfig(rate_limit_seconds=0.01, max_retries=1)
        cache_config = CacheConfig(cache_dir=tmp_path)
        cache = FileCache(cache_config)
        return BaseScraper(config, cache)

    @pytest.mark.asyncio
    async def test_fetch_page_success(self, scraper: BaseScraper) -> None:
        with respx.mock:
            route = respx.get("https://example.com/page").respond(200, text="hello")
            async with scraper:
                result = await scraper.fetch_page("https://example.com/page")
            assert result == "hello"
            assert route.called

    @pytest.mark.asyncio
    async def test_fetch_page_404(self, scraper: BaseScraper) -> None:
        with respx.mock:
            respx.get("https://example.com/404").respond(404)
            async with scraper:
                result = await scraper.fetch_page("https://example.com/404")
            assert result is None

    @pytest.mark.asyncio
    async def test_fetch_page_unsafe_url(self, scraper: BaseScraper) -> None:
        async with scraper:
            result = await scraper.fetch_page("file:///etc/passwd")
        assert result is None

    @pytest.mark.asyncio
    async def test_fetch_page_caching(self, scraper: BaseScraper) -> None:
        with respx.mock:
            route = respx.get("https://example.com/cached").respond(200, text="cached")
            async with scraper:
                result1 = await scraper.fetch_page("https://example.com/cached")
                result2 = await scraper.fetch_page("https://example.com/cached")
            assert result1 == "cached"
            assert result2 == "cached"
            assert route.call_count == 1
