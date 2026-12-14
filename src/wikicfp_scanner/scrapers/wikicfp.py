"""WikiCFP scraper for conference listings."""

from __future__ import annotations

import logging
import re
from collections.abc import AsyncIterator, Iterator
from datetime import date, datetime
from typing import cast
from urllib.parse import quote

from bs4 import BeautifulSoup, Tag

from ..cache.file_cache import FileCache
from ..config import CS_CATEGORIES, ScraperConfig
from ..models import Conference
from .base import BaseScraper

logger = logging.getLogger(__name__)

_EVENT_HREF = re.compile(r"eventid=(\d+)")

# Date formats seen on WikiCFP pages (plus a few common fallbacks).
_DATE_FORMATS = (
    "%b %d, %Y",  # Jan 15, 2025
    "%B %d, %Y",  # January 15, 2025
    "%Y-%m-%d",  # 2025-01-15
    "%d-%b-%Y",  # 15-Jan-2025
    "%d %b %Y",  # 15 Jan 2025
    "%d %B %Y",  # 15 January 2025
    "%m/%d/%Y",  # 01/15/2025
)

# Links on every WikiCFP page that are never a conference website.
_SITE_CHROME_HOSTS = (
    "wikicfp.com",
    "todordimitrov.de",
    "play.google.com",
    "semanticscholar.org",
    "twitter.com",
    "facebook.com",
    "linkedin.com",
    "plus.google.com",
    "creativecommons.org",
    "clustrmaps.com",
)


def parse_date(text: str | None) -> date | None:
    """Parse a WikiCFP date string into a ``date``.

    Handles values such as ``"Jan 15, 2025"``, ``"TBD"`` and ``"N/A"``, and
    deadline cells like ``"Sep 11, 2026 (Sep 4, 2026)"``, where the first date
    is the one WikiCFP sorts by and the bracketed one is a secondary deadline.
    """
    if not text:
        return None
    text = " ".join(text.split())
    text = text.split("(")[0].strip()
    if not text or text.upper() in ("TBD", "TBA", "N/A", "NA"):
        return None
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def parse_date_range(text: str | None) -> tuple[date, date] | None:
    """Parse a conference date range.

    Supports ``"Dec 29, 2026 - Dec 30, 2026"`` (WikiCFP's format),
    ``"Jan 15-17, 2025"`` and ``"Jan 15 - Feb 17, 2025"``.
    """
    if not text:
        return None
    text = " ".join(text.split())

    if " - " in text:
        left, right = (part.strip() for part in text.split(" - ", 1))
        start, end = parse_date(left), parse_date(right)
        if start and end:
            return (start, end)

    match = re.fullmatch(r"(\w+)\s+(\d+)\s*-\s*(\d+),?\s*(\d{4})", text)
    if match:
        month, start_day, end_day, year = match.groups()
        start = parse_date(f"{month} {start_day}, {year}")
        end = parse_date(f"{month} {end_day}, {year}")
        if start and end:
            return (start, end)

    match = re.fullmatch(r"(\w+)\s+(\d+)\s*-\s*(\w+)\s+(\d+),?\s*(\d{4})", text)
    if match:
        month1, day1, month2, day2, year = match.groups()
        start = parse_date(f"{month1} {day1}, {year}")
        end = parse_date(f"{month2} {day2}, {year}")
        if start and end:
            return (start, end)

    return None


class WikiCFPScraper(BaseScraper):
    """Scrapes WikiCFP for conference listings."""

    # WikiCFP does not serve HTTPS (port 443 refuses connections).
    BASE_URL = "http://www.wikicfp.com"
    CATEGORY_URL = f"{BASE_URL}/cfp/call?conference="
    EVENT_URL = f"{BASE_URL}/cfp/servlet/event.showcfp?eventid="

    def __init__(self, config: ScraperConfig, cache: FileCache | None = None) -> None:
        super().__init__(config, cache)
        self.listing_requests = 0
        self.listing_failures = 0

    def category_url(self, category: str, page: int = 1) -> str:
        url = f"{self.CATEGORY_URL}{quote(category)}"
        return url if page <= 1 else f"{url}&page={page}"

    async def scrape_category(
        self,
        category: str,
        max_pages: int = 1,
        stop_before: date | None = None,
    ) -> AsyncIterator[Conference]:
        """Scrape conferences from a category listing.

        WikiCFP lists a category newest-deadline-first, 20 events per page.

        Args:
            category: Category name to scrape.
            max_pages: Maximum listing pages to fetch.
            stop_before: Stop paging once a page's earliest deadline is before
                this date (later pages only hold older deadlines).

        Yields:
            Conference objects for each event row.
        """
        for page in range(1, max(1, max_pages) + 1):
            url = self.category_url(category, page)
            self.listing_requests += 1
            content = await self.fetch_page(url, cache_type="conference")
            if not content:
                self.listing_failures += 1
                return

            conferences = list(self.parse_category_page(content))
            for conf in conferences:
                yield conf

            if not conferences:
                return
            deadlines = [c.submission_deadline for c in conferences if c.submission_deadline]
            if stop_before and deadlines and min(deadlines) < stop_before:
                return

    async def scrape_all_categories(
        self,
        categories: list[str] | None = None,
        max_pages: int = 1,
        stop_before: date | None = None,
    ) -> AsyncIterator[Conference]:
        """Scrape conferences from several categories, deduplicated by event id."""
        categories = categories or CS_CATEGORIES
        seen: dict[int, Conference] = {}

        for category in categories:
            async for conf in self.scrape_category(category, max_pages, stop_before):
                if conf.event_id in seen:
                    if category not in seen[conf.event_id].categories:
                        seen[conf.event_id].categories.append(category)
                    continue
                conf.categories.append(category)
                seen[conf.event_id] = conf
                yield conf

    async def get_conference_details(self, conf: Conference) -> Conference:
        """Fetch the event page and fill in CFP text, website, dates and location."""
        content = await self.fetch_page(f"{self.EVENT_URL}{conf.event_id}", cache_type="cfp")
        if not content:
            return conf
        self.parse_event_page(content, conf)
        return conf

    # ------------------------------------------------------------------
    # Parsing (pure functions of the HTML; tested against saved pages)
    # ------------------------------------------------------------------

    def parse_category_page(self, content: str) -> Iterator[Conference]:
        """Parse a category listing page."""
        soup = self.parse_html(content)
        for first_row in self._find_event_rows(soup):
            try:
                conference = self._parse_event_rows(first_row)
            except Exception:
                logger.warning("Skipping malformed event row", exc_info=True)
                continue
            if conference:
                yield conference

    def parse_event_page(self, content: str, conf: Conference) -> Conference:
        """Parse an event (CFP) page into ``conf``."""
        soup = self.parse_html(content)

        cfp_div = soup.find("div", class_="cfp")
        if isinstance(cfp_div, Tag):
            conf.cfp_text = cfp_div.get_text(separator="\n", strip=True)
            conf.topics = self._extract_list_topics(cfp_div) or self._extract_topics(conf.cfp_text)

        conf.website_url = self._extract_website_url(soup)
        self._parse_info_table(soup, conf)

        if not conf.name or not conf.acronym:
            title = soup.find("span", attrs={"property": "dc:title"})
            desc = soup.find("span", attrs={"property": "dc:description"})
            if isinstance(title, Tag) and not conf.acronym:
                conf.acronym = " ".join(str(title.get("content", "")).split())
            if isinstance(desc, Tag) and not conf.name:
                conf.name = " ".join(str(desc.get("content", "")).split())
        return conf

    def _find_event_rows(self, soup: BeautifulSoup) -> Iterator[Tag]:
        """Yield the first row of each two-row event entry in the listing table.

        Only rows whose *own* cells hold the event link count; this skips the
        layout rows that merely contain the nested listing table.
        """
        for row in soup.find_all("tr"):
            cells = row.find_all("td", recursive=False)
            if not cells:
                continue
            link = cells[0].find("a", href=_EVENT_HREF)
            if link and cells[0].find("table") is None:
                yield row

    def _parse_event_rows(self, row: Tag) -> Conference | None:
        """Parse an event entry: (acronym link, full name) + (when, where, deadline)."""
        cells = row.find_all("td", recursive=False)
        link = cast(Tag, cells[0].find("a", href=_EVENT_HREF))
        match = _EVENT_HREF.search(cast(str, link.get("href", "")))
        if not match:
            return None

        event_id = int(match.group(1))
        acronym = " ".join(link.get_text().split())
        name = " ".join(cells[1].get_text().split()) if len(cells) > 1 else ""
        if not name:
            name = acronym

        deadline: date | None = None
        start: date | None = None
        end: date | None = None
        location: str | None = None

        detail_row = row.find_next_sibling("tr")
        if isinstance(detail_row, Tag) and not detail_row.find("a", href=_EVENT_HREF):
            detail_cells = [
                " ".join(td.get_text().split()) for td in detail_row.find_all("td", recursive=False)
            ]
            if len(detail_cells) >= 3:
                when, where, deadline_text = detail_cells[:3]
                dates = parse_date_range(when)
                if dates:
                    start, end = dates
                location = where if where and where.upper() != "N/A" else None
                deadline = parse_date(deadline_text)

        return Conference(
            event_id=event_id,
            name=name,
            acronym=acronym,
            wikicfp_url=f"{self.EVENT_URL}{event_id}",
            submission_deadline=deadline,
            conference_start=start,
            conference_end=end,
            location=location,
        )

    def _extract_website_url(self, soup: BeautifulSoup) -> str | None:
        """Extract the conference website from an event page.

        WikiCFP publishes it as ``<span property="dc:source" content=...>`` and
        as a ``Link: <a ...>`` line. Nav/share links on the page are ignored.
        """
        source = soup.find("span", attrs={"property": "dc:source"})
        if isinstance(source, Tag):
            href = str(source.get("content", "")).strip()
            if href.startswith(("http://", "https://")):
                return href

        for cell in soup.find_all("td"):
            text = cell.get_text(" ", strip=True)
            if text.startswith("Link:") and not cell.find("table"):
                link = cell.find("a", href=True)
                if isinstance(link, Tag):
                    href = str(link.get("href", "")).strip()
                    if href.startswith(("http://", "https://")) and not self._is_chrome(href):
                        return href
        return None

    @staticmethod
    def _extract_list_topics(cfp_div: Tag) -> list[str]:
        """Topics from the first bulleted list in the CFP (most CFPs use one)."""
        topics: list[str] = []
        for li in cfp_div.find_all("li"):
            # lxml nests unclosed <li> tags; take only the item's own text.
            own = " ".join(
                str(t).strip() for t in li.find_all(string=True, recursive=False) if t.strip()
            )
            own = " ".join(own.split())
            if 3 < len(own) < 100 and own.lower() not in (t.lower() for t in topics):
                topics.append(own)
            if len(topics) >= 20:
                break
        return topics

    @staticmethod
    def _is_chrome(href: str) -> bool:
        return any(host in href for host in _SITE_CHROME_HOSTS)

    def _parse_info_table(self, soup: BeautifulSoup, conf: Conference) -> None:
        """Parse the When/Where/Deadline table (``<th>label</th><td>value</td>``)."""
        for th in soup.find_all("th"):
            label = th.get_text(" ", strip=True).lower()
            td = th.find_next_sibling("td")
            if not isinstance(td, Tag):
                continue

            # Prefer the machine-readable ISO date when WikiCFP provides one.
            iso = td.find("span", attrs={"property": "v:startDate"})
            if isinstance(iso, Tag) and iso.get("content"):
                value_date = parse_date(str(iso.get("content"))[:10])
            else:
                value_date = parse_date(td.get_text(" ", strip=True))
            value = " ".join(td.get_text(" ", strip=True).split())

            if "submission" in label and "deadline" in label:
                conf.submission_deadline = value_date
            elif "notification" in label:
                conf.notification_date = value_date
            elif label == "when":
                dates = parse_date_range(value)
                if dates:
                    conf.conference_start, conf.conference_end = dates
            elif label == "where":
                conf.location = value if value and value.upper() != "N/A" else None

    # Kept as methods for backward compatibility with callers/tests.
    def _parse_date(self, text: str) -> date | None:
        return parse_date(text)

    def _parse_date_range(self, text: str) -> tuple[date, date] | None:
        return parse_date_range(text)

    def _extract_topics(self, cfp_text: str) -> list[str]:
        """Extract topics from CFP text."""
        if not cfp_text:
            return []

        topics = []

        # Look for common patterns indicating topic lists
        patterns = [
            r"topics?\s+(?:of\s+)?interest\s*(?:include)?[:\s]*(.*?)(?:\n\n|\n(?=[A-Z])|$)",
            r"areas?\s+(?:of\s+)?interest[:\s]*(.*?)(?:\n\n|\n(?=[A-Z])|$)",
            r"submissions?\s+(?:are\s+)?(?:invited|welcome(?:d)?)\s+(?:in|on)[:\s]*(.*?)(?:\n\n|$)",
            r"call\s+for\s+papers?[:\s]*(.*?)(?:submission|important\s+date)",
        ]

        for pattern in patterns:
            match = re.search(pattern, cfp_text, re.IGNORECASE | re.DOTALL)
            if match:
                topic_text = match.group(1)
                # Split on common delimiters
                items = re.split(r"[,;\n•\-\*]", topic_text)
                for item in items:
                    item = item.strip()
                    # Filter out non-topic items
                    if item and len(item) > 3 and len(item) < 100:
                        topics.append(item)

        # Deduplicate and limit
        seen = set()
        unique_topics = []
        for topic in topics:
            topic_lower = topic.lower()
            if topic_lower not in seen:
                seen.add(topic_lower)
                unique_topics.append(topic)

        return unique_topics[:20]
