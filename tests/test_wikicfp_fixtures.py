"""Parse saved WikiCFP pages (tests/fixtures/wikicfp) and exercise paging with mocked HTTP."""

from datetime import date
from pathlib import Path

import pytest
import respx

from wikicfp_scanner.config import ScraperConfig
from wikicfp_scanner.models import Conference
from wikicfp_scanner.scrapers.base import HostRateLimiter
from wikicfp_scanner.scrapers.wikicfp import WikiCFPScraper, parse_date, parse_date_range

FIXTURES = Path(__file__).parent / "fixtures" / "wikicfp"
CATEGORY_PAGE = (FIXTURES / "category_page.html").read_text(encoding="utf-8")
EVENT_PAGE = (FIXTURES / "event_page.html").read_text(encoding="utf-8")


@pytest.fixture(autouse=True)
def _reset_rate_limiter() -> None:
    HostRateLimiter.reset()


@pytest.fixture
def scraper() -> WikiCFPScraper:
    return WikiCFPScraper(ScraperConfig(rate_limit_seconds=0.0, max_retries=1), cache=None)


class TestCategoryPage:
    def test_parses_each_event_once(self, scraper: WikiCFPScraper) -> None:
        confs = list(scraper.parse_category_page(CATEGORY_PAGE))
        assert [c.event_id for c in confs] == [194196, 199941, 192038, 199835]

    def test_acronym_and_full_name_come_from_separate_cells(self, scraper) -> None:
        conf = list(scraper.parse_category_page(CATEGORY_PAGE))[2]
        assert conf.acronym == "BLKCA 2026"
        assert conf.name == "4th International Conference on Blockchain and Applications"

    def test_reads_when_where_deadline_from_second_row(self, scraper) -> None:
        conf = list(scraper.parse_category_page(CATEGORY_PAGE))[2]
        assert conf.submission_deadline == date(2026, 12, 12)
        assert conf.conference_start == date(2026, 12, 29)
        assert conf.conference_end == date(2026, 12, 30)
        assert conf.location == "Virtual Conference"

    def test_na_fields_become_none(self, scraper) -> None:
        conf = list(scraper.parse_category_page(CATEGORY_PAGE))[0]
        assert conf.location is None
        assert conf.conference_start is None
        assert conf.submission_deadline == date(2026, 12, 12)

    def test_bracketed_secondary_deadline_is_ignored(self, scraper) -> None:
        conf = list(scraper.parse_category_page(CATEGORY_PAGE))[3]
        assert conf.acronym == "ICPM 2027"
        assert conf.submission_deadline == date(2026, 9, 11)

    def test_garbage_html_yields_nothing(self, scraper) -> None:
        assert list(scraper.parse_category_page("<html><body>nope</body></html>")) == []


class TestEventPage:
    def _parse(self, scraper: WikiCFPScraper) -> Conference:
        conf = Conference(event_id=192038, name="", acronym="", wikicfp_url="")
        return scraper.parse_event_page(EVENT_PAGE, conf)

    def test_website_is_the_conference_link_not_site_chrome(self, scraper) -> None:
        # The page's first external link is WikiCFP's iPhone app; it must be skipped.
        assert self._parse(scraper).website_url == "https://blkca2026.org/index"

    def test_dates_and_location(self, scraper) -> None:
        conf = self._parse(scraper)
        assert conf.submission_deadline == date(2026, 12, 12)
        assert conf.notification_date == date(2026, 12, 20)
        assert (conf.conference_start, conf.conference_end) == (
            date(2026, 12, 29),
            date(2026, 12, 30),
        )
        assert conf.location == "Virtual Conference"

    def test_dates_are_dates_not_datetimes(self, scraper) -> None:
        conf = self._parse(scraper)
        assert type(conf.submission_deadline) is date
        # Subtracting from date.today() used to raise TypeError with datetimes.
        assert isinstance((conf.submission_deadline - date.today()).days, int)

    def test_names_filled_from_metadata_when_missing(self, scraper) -> None:
        conf = self._parse(scraper)
        assert conf.acronym == "BLKCA 2026"
        assert conf.name == "4th International Conference on Blockchain and Applications"

    def test_topics_from_bulleted_list(self, scraper) -> None:
        topics = self._parse(scraper).topics
        assert topics[0] == "Attacks and Vulnerabilities of Blockchain"
        assert "Blockchain and AI" in topics
        assert len(topics) == 20

    def test_cfp_text_extracted(self, scraper) -> None:
        assert "Scope & Topics" in (self._parse(scraper).cfp_text or "")


class TestDates:
    @pytest.mark.parametrize(
        "text,expected",
        [
            ("Dec 12, 2026", date(2026, 12, 12)),
            ("  Dec 12,   2026 ", date(2026, 12, 12)),
            ("Sep 11, 2026 (Sep 4, 2026)", date(2026, 9, 11)),
            ("2026-12-12", date(2026, 12, 12)),
            ("TBD", None),
            ("N/A", None),
            ("Feb 30, 2026", None),
        ],
    )
    def test_parse_date(self, text: str, expected: date | None) -> None:
        assert parse_date(text) == expected

    def test_wikicfp_range_format(self) -> None:
        assert parse_date_range("Dec 29, 2026 - Dec 30, 2026") == (
            date(2026, 12, 29),
            date(2026, 12, 30),
        )
        assert parse_date_range("N/A") is None


class TestPaging:
    @pytest.mark.asyncio
    async def test_follows_pages_until_deadlines_are_too_old(self, scraper) -> None:
        base = "http://www.wikicfp.com/cfp/call?conference=machine%20learning"
        with respx.mock:
            p1 = respx.get(base).respond(200, text=CATEGORY_PAGE)
            p2 = respx.get(f"{base}&page=2").respond(200, text=CATEGORY_PAGE)
            async with scraper:
                # The fixture's oldest deadline is 2026-09-11, so paging stops after page 1.
                confs = [
                    c
                    async for c in scraper.scrape_category(
                        "machine learning", max_pages=5, stop_before=date(2026, 10, 1)
                    )
                ]
        assert len(confs) == 4
        assert p1.call_count == 1
        assert p2.call_count == 0

    @pytest.mark.asyncio
    async def test_fetches_up_to_max_pages(self, scraper) -> None:
        base = "http://www.wikicfp.com/cfp/call?conference=machine%20learning"
        with respx.mock:
            respx.get(base).respond(200, text=CATEGORY_PAGE)
            p2 = respx.get(f"{base}&page=2").respond(200, text=CATEGORY_PAGE)
            p3 = respx.get(f"{base}&page=3").respond(200, text=CATEGORY_PAGE)
            async with scraper:
                confs = [c async for c in scraper.scrape_category("machine learning", max_pages=2)]
        assert len(confs) == 8
        assert p2.call_count == 1
        assert p3.call_count == 0

    @pytest.mark.asyncio
    async def test_dedupes_across_categories_and_records_all_categories(self, scraper) -> None:
        with respx.mock:
            respx.get(url__startswith="http://www.wikicfp.com/cfp/call").respond(
                200, text=CATEGORY_PAGE
            )
            async with scraper:
                confs = [c async for c in scraper.scrape_all_categories(["a", "b"])]
        assert len(confs) == 4
        assert confs[0].categories == ["a", "b"]

    @pytest.mark.asyncio
    async def test_counts_listing_failures(self, scraper) -> None:
        with respx.mock:
            respx.get(url__startswith="http://www.wikicfp.com/cfp/call").respond(500)
            async with scraper:
                confs = [c async for c in scraper.scrape_all_categories(["a", "b"])]
        assert confs == []
        assert scraper.listing_requests == 2
        assert scraper.listing_failures == 2
