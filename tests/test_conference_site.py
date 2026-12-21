"""Tests for the conference-site scraper (submission/guidelines discovery)."""

from collections.abc import AsyncIterator

import httpx
import pytest
import respx

from wikicfp_scanner.config import ScraperConfig
from wikicfp_scanner.models import Conference
from wikicfp_scanner.scrapers.conference_site import ConferenceSiteScraper

WEBSITE_URL = "https://example.org/conf/2027/"
GUIDELINES_URL = "https://example.org/guidelines"
EASYCHAIR_URL = "https://easychair.org/conferences/?conf=example2027"
GUIDELINES_LINK_HTML = '<html><body><a href="/guidelines">Author Guidelines</a></body></html>'


@pytest.fixture
async def scraper() -> AsyncIterator[ConferenceSiteScraper]:
    async with ConferenceSiteScraper(ScraperConfig(rate_limit_seconds=0.0)) as site_scraper:
        yield site_scraper


def make_conference(website_url: str | None = WEBSITE_URL) -> Conference:
    return Conference(
        event_id=1,
        name="Example Conference",
        acronym="EX2027",
        wikicfp_url="https://www.wikicfp.com/cfp/servlet/event.showcfp?eventid=1",
        website_url=website_url,
    )


def mock_homepage(html: str, status_code: int = 200) -> None:
    respx.get(WEBSITE_URL).mock(return_value=httpx.Response(status_code, text=html))


def mock_guidelines_page(html: str, status_code: int = 200) -> None:
    mock_homepage(GUIDELINES_LINK_HTML)
    respx.get(GUIDELINES_URL).mock(return_value=httpx.Response(status_code, text=html))


class TestExtractSubmissionUrl:
    async def test_known_submission_domain_wins_over_text_match(
        self, scraper: ConferenceSiteScraper
    ) -> None:
        html = (
            "<html><body>"
            '<a href="/portal/entry">Submit your paper</a>'
            f'<a href="{EASYCHAIR_URL}">Conference portal</a>'
            "</body></html>"
        )
        with respx.mock:
            mock_homepage(html)
            result = await scraper.extract_submission_url(make_conference())
        assert result == EASYCHAIR_URL

    async def test_link_text_keyword_with_relative_href_made_absolute(
        self, scraper: ConferenceSiteScraper
    ) -> None:
        html = '<html><body><a href="/portal/entry">Submit your paper</a></body></html>'
        with respx.mock:
            mock_homepage(html)
            result = await scraper.extract_submission_url(make_conference())
        assert result == "https://example.org/portal/entry"

    async def test_url_path_keyword_matches_without_text_keyword(
        self, scraper: ConferenceSiteScraper
    ) -> None:
        html = '<html><body><a href="/submit-now">Click here</a></body></html>'
        with respx.mock:
            mock_homepage(html)
            result = await scraper.extract_submission_url(make_conference())
        assert result == "https://example.org/submit-now"

    async def test_no_submission_link_returns_none(self, scraper: ConferenceSiteScraper) -> None:
        html = (
            "<html><body>"
            '<a href="/about">About</a><a href="/program">Program</a>'
            "</body></html>"
        )
        with respx.mock:
            mock_homepage(html)
            result = await scraper.extract_submission_url(make_conference())
        assert result is None

    async def test_homepage_fetch_failure_returns_none(
        self, scraper: ConferenceSiteScraper
    ) -> None:
        with respx.mock:
            mock_homepage("not found", status_code=404)
            result = await scraper.extract_submission_url(make_conference())
        assert result is None

    async def test_no_website_url_returns_none_without_http(
        self, scraper: ConferenceSiteScraper
    ) -> None:
        with respx.mock(assert_all_mocked=True):
            result = await scraper.extract_submission_url(make_conference(website_url=None))
        assert result is None


class TestExtractAuthorGuidelinesUrl:
    async def test_relative_guidelines_link_made_absolute(
        self, scraper: ConferenceSiteScraper
    ) -> None:
        html = (
            "<html><body>"
            '<a href="/about">About</a>'
            '<a href="/guidelines">Author Guidelines</a>'
            "</body></html>"
        )
        with respx.mock:
            mock_homepage(html)
            result = await scraper.extract_author_guidelines_url(make_conference())
        assert result == GUIDELINES_URL

    async def test_no_guidelines_link_returns_none(self, scraper: ConferenceSiteScraper) -> None:
        html = '<html><body><a href="/program">Program</a></body></html>'
        with respx.mock:
            mock_homepage(html)
            result = await scraper.extract_author_guidelines_url(make_conference())
        assert result is None

    async def test_no_website_url_returns_none_without_http(
        self, scraper: ConferenceSiteScraper
    ) -> None:
        with respx.mock(assert_all_mocked=True):
            result = await scraper.extract_author_guidelines_url(
                make_conference(website_url=None)
            )
        assert result is None


class TestFetchAuthorGuidelinesText:
    async def test_strips_chrome_and_keeps_main_content(
        self, scraper: ConferenceSiteScraper
    ) -> None:
        html = (
            "<html><head><style>STYLE_MARKER</style>"
            "<script>SCRIPT_MARKER</script></head><body>"
            "<header>HEADER_MARKER</header><nav>NAV_MARKER</nav>"
            "<main><p>Papers must be at most 10 pages.</p></main>"
            "<footer>FOOTER_MARKER</footer></body></html>"
        )
        with respx.mock:
            mock_guidelines_page(html)
            result = await scraper.fetch_author_guidelines_text(make_conference())
        assert result is not None
        assert "Papers must be at most 10 pages." in result
        for marker in (
            "HEADER_MARKER",
            "NAV_MARKER",
            "SCRIPT_MARKER",
            "STYLE_MARKER",
            "FOOTER_MARKER",
        ):
            assert marker not in result

    async def test_text_is_capped_at_10000_characters(
        self, scraper: ConferenceSiteScraper
    ) -> None:
        html = "<html><body><main><p>" + "guideline " * 2000 + "</p></main></body></html>"
        with respx.mock:
            mock_guidelines_page(html)
            result = await scraper.fetch_author_guidelines_text(make_conference())
        assert result is not None
        assert len(result) == 10000

    async def test_fetch_failure_returns_none(self, scraper: ConferenceSiteScraper) -> None:
        with respx.mock:
            mock_guidelines_page("not found", status_code=404)
            result = await scraper.fetch_author_guidelines_text(make_conference())
        assert result is None


class TestExtractSubmissionUrlFromCfp:
    def test_finds_known_submission_system_url(self, scraper: ConferenceSiteScraper) -> None:
        text = (
            "Details at https://example.org/conf/2027/ and submit via "
            f"{EASYCHAIR_URL} before the deadline."
        )
        assert scraper.extract_submission_url_from_cfp(text) == EASYCHAIR_URL

    def test_first_known_submission_system_url_wins(self, scraper: ConferenceSiteScraper) -> None:
        openreview_url = "https://openreview.net/group?id=Example/2027"
        text = f"Submit at {openreview_url} or {EASYCHAIR_URL} today."
        assert scraper.extract_submission_url_from_cfp(text) == openreview_url

    def test_only_unrelated_urls_returns_none(self, scraper: ConferenceSiteScraper) -> None:
        text = "See https://example.org/conf/2027/ and https://example.com/about."
        assert scraper.extract_submission_url_from_cfp(text) is None

    def test_empty_text_returns_none(self, scraper: ConferenceSiteScraper) -> None:
        assert scraper.extract_submission_url_from_cfp("") is None
