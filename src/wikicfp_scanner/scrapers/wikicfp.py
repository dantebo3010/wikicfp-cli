"""WikiCFP scraper for conference listings."""

import logging
import re
from collections.abc import AsyncIterator, Iterator
from datetime import datetime
from typing import cast
from urllib.parse import quote_plus

from bs4 import BeautifulSoup, Tag

from ..config import CS_CATEGORIES
from ..models import Conference
from .base import BaseScraper

logger = logging.getLogger(__name__)


class WikiCFPScraper(BaseScraper):
    """Scrapes WikiCFP for conference listings."""

    BASE_URL = "https://www.wikicfp.com"
    CATEGORY_URL = f"{BASE_URL}/cfp/call?conference="
    EVENT_URL = f"{BASE_URL}/cfp/servlet/event.showcfp?eventid="

    async def scrape_category(self, category: str) -> AsyncIterator[Conference]:
        """Scrape all conferences from a category page.

        Args:
            category: Category name to scrape

        Yields:
            Conference objects for each found conference
        """
        url = f"{self.CATEGORY_URL}{quote_plus(category)}"
        content = await self.fetch_page(url, cache_type="conference")

        if not content:
            return

        soup = self.parse_html(content)

        # WikiCFP uses tables for conference listings
        for event_row in self._find_event_rows(soup):
            try:
                conference = self._parse_event_row(event_row, category)
                if conference:
                    yield conference
            except Exception:
                logger.warning("Skipping malformed event row in category %s", category)
                continue

    async def scrape_all_categories(
        self,
        categories: list[str] | None = None,
    ) -> AsyncIterator[Conference]:
        """Scrape conferences from all CS categories.

        Args:
            categories: Optional list of categories to scrape (defaults to CS_CATEGORIES)

        Yields:
            Conference objects, deduplicated by event_id
        """
        categories = categories or CS_CATEGORIES
        seen_ids: set[int] = set()

        for category in categories:
            async for conf in self.scrape_category(category):
                if conf.event_id not in seen_ids:
                    seen_ids.add(conf.event_id)
                    conf.categories.append(category)
                    yield conf

    async def get_conference_details(self, conf: Conference) -> Conference:
        """Fetch detailed CFP information for a conference.

        Args:
            conf: Conference with basic info

        Returns:
            Conference with detailed info populated
        """
        url = f"{self.EVENT_URL}{conf.event_id}"
        content = await self.fetch_page(url, cache_type="cfp")

        if not content:
            return conf

        soup = self.parse_html(content)

        # Extract CFP text from the main content area
        cfp_div = soup.find("div", class_="cfp")
        if cfp_div:
            conf.cfp_text = cfp_div.get_text(separator="\n", strip=True)
            conf.topics = self._extract_topics(conf.cfp_text)

        # Find conference website URL
        conf.website_url = self._extract_website_url(soup)

        # Parse info table for dates and location
        self._parse_info_table(soup, conf)

        return conf

    def _find_event_rows(self, soup: BeautifulSoup) -> Iterator[Tag]:
        """Find event rows in WikiCFP listing table."""
        # Look for rows containing links to event pages
        for row in soup.find_all("tr"):
            link = row.find("a", href=re.compile(r"eventid=\d+"))
            if link:
                yield row

    def _parse_event_row(self, row: Tag, category: str) -> Conference | None:
        """Parse a table row into a Conference object."""
        link = cast(Tag, row.find("a", href=re.compile(r"eventid=\d+")))
        if not link:
            return None

        href = cast(str, link.get("href", ""))
        match = re.search(r"eventid=(\d+)", href)
        if not match:
            return None

        event_id = int(match.group(1))
        name = link.get_text(strip=True)

        # Extract acronym (usually before colon or first word)
        if ":" in name:
            acronym = name.split(":")[0].strip()
        else:
            # Try to find acronym pattern (all caps word)
            acronym_match = re.search(r"\b([A-Z]{2,}(?:\s*\d{2,4})?)\b", name)
            acronym = acronym_match.group(1) if acronym_match else name.split()[0]

        # Extract deadline from row cells
        cells = row.find_all("td")
        deadline: datetime | None = None
        for cell in cells:
            text = cell.get_text(strip=True)
            parsed = self._parse_date(text)
            if parsed:
                deadline = parsed
                break

        return Conference(
            event_id=event_id,
            name=name,
            acronym=acronym,
            wikicfp_url=f"{self.EVENT_URL}{event_id}",
            submission_deadline=deadline,
        )

    def _extract_website_url(self, soup: BeautifulSoup) -> str | None:
        """Extract conference website URL from CFP page."""
        # Look for external links (not wikicfp links)
        for link in soup.find_all("a", href=True):
            href = cast(str, link.get("href", ""))
            link_text = link.get_text(strip=True).lower()

            # Skip wikicfp internal links
            if "wikicfp" in href:
                continue

            # Look for links that might be conference website
            if href.startswith("http") and any(
                keyword in link_text
                for keyword in ["website", "homepage", "conference", "www", "link"]
            ):
                return href

        # Fallback: look for any http link that's not wikicfp
        for link in soup.find_all("a", href=True):
            href = cast(str, link.get("href", ""))
            if href.startswith("http") and "wikicfp" not in href:
                return href

        return None

    def _parse_info_table(self, soup: BeautifulSoup, conf: Conference) -> None:
        """Parse the info table for dates and location."""
        # Look for table with conference info
        for table in soup.find_all("table"):
            for row in table.find_all("tr"):
                cells = row.find_all(["th", "td"])
                if len(cells) < 2:
                    continue

                label = cells[0].get_text(strip=True).lower()
                value = cells[1].get_text(strip=True)

                if "submission" in label and "deadline" in label:
                    conf.submission_deadline = self._parse_date(value)
                elif "notification" in label:
                    conf.notification_date = self._parse_date(value)
                elif "when" in label:
                    dates = self._parse_date_range(value)
                    if dates:
                        conf.conference_start, conf.conference_end = dates
                elif "where" in label:
                    conf.location = value

    def _parse_date(self, text: str) -> datetime | None:
        """Parse various date formats from WikiCFP."""
        if not text:
            return None

        text = text.strip()
        if text.upper() in ("TBD", "TBA", "N/A", ""):
            return None

        formats = [
            "%b %d, %Y",  # Jan 15, 2025
            "%B %d, %Y",  # January 15, 2025
            "%Y-%m-%d",  # 2025-01-15
            "%d-%b-%Y",  # 15-Jan-2025
            "%d %b %Y",  # 15 Jan 2025
            "%d %B %Y",  # 15 January 2025
            "%m/%d/%Y",  # 01/15/2025
        ]

        for fmt in formats:
            try:
                return datetime.strptime(text, fmt)
            except ValueError:
                continue

        return None

    def _parse_date_range(self, text: str) -> tuple | None:
        """Parse date range like 'Jan 15-17, 2025' or 'Jan 15 - Jan 17, 2025'."""
        if not text:
            return None

        # Try pattern: "Month Day-Day, Year"
        match = re.match(r"(\w+)\s+(\d+)\s*-\s*(\d+),?\s*(\d{4})", text)
        if match:
            month, start_day, end_day, year = match.groups()
            try:
                start = datetime.strptime(f"{month} {start_day}, {year}", "%b %d, %Y")
                end = datetime.strptime(f"{month} {end_day}, {year}", "%b %d, %Y")
                return (start, end)
            except ValueError:
                pass

        # Try pattern: "Month Day - Month Day, Year"
        match = re.match(r"(\w+)\s+(\d+)\s*-\s*(\w+)\s+(\d+),?\s*(\d{4})", text)
        if match:
            month1, day1, month2, day2, year = match.groups()
            try:
                start = datetime.strptime(f"{month1} {day1}, {year}", "%b %d, %Y")
                end = datetime.strptime(f"{month2} {day2}, {year}", "%b %d, %Y")
                return (start, end)
            except ValueError:
                pass

        return None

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
