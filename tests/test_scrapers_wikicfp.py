"""Tests for WikiCFP scraper."""

from datetime import date

import pytest

from wikicfp_scanner.scrapers.wikicfp import WikiCFPScraper


class TestWikiCFPScraper:
    @pytest.fixture
    def scraper(self) -> WikiCFPScraper:
        from wikicfp_scanner.config import ScraperConfig

        config = ScraperConfig(rate_limit_seconds=0.01, max_retries=1)
        return WikiCFPScraper(config, cache=None)

    def test_base_url_is_http(self) -> None:
        # www.wikicfp.com refuses connections on port 443.
        assert WikiCFPScraper.BASE_URL == "http://www.wikicfp.com"

    def test_parse_date_formats(self, scraper: WikiCFPScraper) -> None:
        assert scraper._parse_date("Jan 15, 2025") == date(2025, 1, 15)
        assert scraper._parse_date("January 15, 2025") == date(2025, 1, 15)
        assert scraper._parse_date("2025-01-15") == date(2025, 1, 15)
        assert scraper._parse_date("15-Jan-2025") == date(2025, 1, 15)
        assert scraper._parse_date("01/15/2025") == date(2025, 1, 15)

    def test_parse_date_invalid(self, scraper: WikiCFPScraper) -> None:
        assert scraper._parse_date("TBD") is None
        assert scraper._parse_date("N/A") is None
        assert scraper._parse_date("") is None
        assert scraper._parse_date("not a date") is None

    def test_parse_date_range(self, scraper: WikiCFPScraper) -> None:
        start, end = scraper._parse_date_range("Jan 15-17, 2025")
        assert start == date(2025, 1, 15)
        assert end == date(2025, 1, 17)

    def test_parse_date_range_cross_month(self, scraper: WikiCFPScraper) -> None:
        start, end = scraper._parse_date_range("Jan 15 - Feb 17, 2025")
        assert start == date(2025, 1, 15)
        assert end == date(2025, 2, 17)

    def test_extract_topics(self, scraper: WikiCFPScraper) -> None:
        text = (
            "Topics of interest include: machine learning, "
            "natural language processing, computer vision.\n\nSubmission"
        )
        topics = scraper._extract_topics(text)
        assert "machine learning" in topics
        assert "natural language processing" in topics
