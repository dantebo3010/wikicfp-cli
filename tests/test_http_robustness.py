"""Retry, backoff, Retry-After and rate-limit behaviour of BaseScraper (mocked HTTP)."""

import time

import httpx
import pytest
import respx

from wikicfp_scanner.cache.file_cache import FileCache
from wikicfp_scanner.config import CacheConfig, ScraperConfig
from wikicfp_scanner.scrapers.base import BaseScraper, HostRateLimiter, parse_retry_after


@pytest.fixture(autouse=True)
def _reset_rate_limiter() -> None:
    HostRateLimiter.reset()


def make_scraper(tmp_path, **overrides) -> BaseScraper:
    settings = {
        "rate_limit_seconds": 0.0,
        "max_retries": 3,
        "retry_backoff": 0.01,
        "max_retry_wait_seconds": 0.05,
    }
    settings.update(overrides)
    return BaseScraper(ScraperConfig(**settings), FileCache(CacheConfig(cache_dir=tmp_path)))


@pytest.mark.asyncio
async def test_retries_on_503_then_succeeds(tmp_path) -> None:
    with respx.mock:
        route = respx.get("https://example.com/flaky").mock(
            side_effect=[httpx.Response(503), httpx.Response(503), httpx.Response(200, text="ok")]
        )
        async with make_scraper(tmp_path) as scraper:
            assert await scraper.fetch_page("https://example.com/flaky") == "ok"
        assert route.call_count == 3


@pytest.mark.asyncio
async def test_404_is_not_retried(tmp_path) -> None:
    with respx.mock:
        route = respx.get("https://example.com/missing").respond(404)
        async with make_scraper(tmp_path) as scraper:
            assert await scraper.fetch_page("https://example.com/missing") is None
            assert scraper.last_failure is not None
            assert scraper.last_failure.kind == "not_found"
        assert route.call_count == 1


@pytest.mark.asyncio
async def test_429_exhausts_retries_and_reports_rate_limited(tmp_path) -> None:
    with respx.mock:
        route = respx.get("https://example.com/busy").respond(429, headers={"Retry-After": "0"})
        async with make_scraper(tmp_path) as scraper:
            assert await scraper.fetch_page("https://example.com/busy") is None
            assert scraper.last_failure is not None
            assert scraper.last_failure.kind == "rate_limited"
        assert route.call_count == 3


@pytest.mark.asyncio
async def test_connection_error_is_retried_and_reported_as_network(tmp_path) -> None:
    with respx.mock:
        route = respx.get("https://example.com/down").mock(side_effect=httpx.ConnectError("boom"))
        async with make_scraper(tmp_path, max_retries=2) as scraper:
            assert await scraper.fetch_page("https://example.com/down") is None
            assert scraper.last_failure is not None
            assert scraper.last_failure.kind == "network"
        assert route.call_count == 2


@pytest.mark.asyncio
async def test_timeout_is_retried(tmp_path) -> None:
    with respx.mock:
        respx.get("https://example.com/slow").mock(
            side_effect=[httpx.ReadTimeout("slow"), httpx.Response(200, text="late")]
        )
        async with make_scraper(tmp_path) as scraper:
            assert await scraper.fetch_page("https://example.com/slow") == "late"


@pytest.mark.asyncio
async def test_non_html_content_is_skipped(tmp_path) -> None:
    with respx.mock:
        respx.get("https://example.com/guide.pdf").respond(
            200, content=b"%PDF-1.7", headers={"content-type": "application/pdf"}
        )
        async with make_scraper(tmp_path) as scraper:
            assert await scraper.fetch_page("https://example.com/guide.pdf") is None


@pytest.mark.asyncio
async def test_sends_user_agent_without_email(tmp_path) -> None:
    with respx.mock:
        route = respx.get("https://example.com/ua").respond(200, text="ok")
        async with make_scraper(tmp_path) as scraper:
            await scraper.fetch_page("https://example.com/ua")
        ua = route.calls[0].request.headers["user-agent"]
        assert ua.startswith("wikicfp-scanner/")
        assert "github.com/dipankar/wikicfp-cli" in ua
        assert "@" not in ua


@pytest.mark.asyncio
async def test_rate_limit_spaces_requests_to_same_host(tmp_path) -> None:
    with respx.mock:
        respx.get(url__regex=r"https://a\.example/.*").respond(200, text="a")
        respx.get(url__regex=r"https://b\.example/.*").respond(200, text="b")
        async with make_scraper(tmp_path, rate_limit_seconds=0.2) as scraper:
            start = time.monotonic()
            await scraper.fetch_page("https://a.example/1", use_cache=False)
            await scraper.fetch_page("https://b.example/1", use_cache=False)
            other_host = time.monotonic() - start
            await scraper.fetch_page("https://a.example/2", use_cache=False)
            same_host = time.monotonic() - start
    assert other_host < 0.15  # a different host is not held back
    assert same_host >= 0.18  # second request to a.example waited ~0.2s


@pytest.mark.asyncio
async def test_rate_limit_is_shared_across_scraper_instances(tmp_path) -> None:
    with respx.mock:
        respx.get(url__regex=r"https://a\.example/.*").respond(200, text="a")
        start = time.monotonic()
        async with make_scraper(tmp_path, rate_limit_seconds=0.2) as first:
            await first.fetch_page("https://a.example/1", use_cache=False)
        async with make_scraper(tmp_path, rate_limit_seconds=0.2) as second:
            await second.fetch_page("https://a.example/2", use_cache=False)
        assert time.monotonic() - start >= 0.18


@pytest.mark.asyncio
async def test_cache_hit_skips_network_and_rate_limit(tmp_path) -> None:
    with respx.mock:
        route = respx.get("https://example.com/c").respond(200, text="cached")
        async with make_scraper(tmp_path, rate_limit_seconds=5.0) as scraper:
            await scraper.fetch_page("https://example.com/c")
            start = time.monotonic()
            assert await scraper.fetch_page("https://example.com/c") == "cached"
            assert time.monotonic() - start < 0.5
        assert route.call_count == 1


def test_parse_retry_after() -> None:
    assert parse_retry_after("7") == 7.0
    assert parse_retry_after(None) is None
    assert parse_retry_after("garbage") is None
    assert parse_retry_after("Wed, 21 Oct 2015 07:28:00 GMT") == 0.0  # in the past


def test_cache_entries_expire(tmp_path) -> None:
    cache = FileCache(CacheConfig(cache_dir=tmp_path, cfp_ttl_hours=0))
    cache.set("https://example.com/x", "v", "cfp")
    time.sleep(0.01)
    assert cache.get("https://example.com/x", "cfp") is None
