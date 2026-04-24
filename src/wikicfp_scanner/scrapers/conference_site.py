"""Conference website scraper for submission links and author guidelines."""

import re
from typing import cast
from urllib.parse import urljoin, urlparse

from ..config import SUBMISSION_SYSTEMS
from ..models import Conference
from .base import BaseScraper


class ConferenceSiteScraper(BaseScraper):
    """Scrapes conference websites for submission links and author guidelines."""

    async def extract_submission_url(self, conf: Conference) -> str | None:
        """Extract submission system URL from conference website.

        Args:
            conf: Conference with website_url populated

        Returns:
            Submission URL if found, None otherwise
        """
        if not conf.website_url:
            return None

        content = await self.fetch_page(conf.website_url, cache_type="website")
        if not content:
            return None

        soup = self.parse_html(content)

        # Strategy 1: Look for known submission system domains
        for _system_name, domain in SUBMISSION_SYSTEMS.items():
            for link in soup.find_all("a", href=True):
                href = cast(str, link.get("href", ""))
                if domain in href:
                    return href

        # Strategy 2: Look for submission-related link text
        submission_keywords = [
            "submit",
            "submission",
            "paper submission",
            "submit paper",
            "author",
            "upload",
        ]

        for link in soup.find_all("a", href=True):
            link_text = link.get_text(strip=True).lower()
            href = cast(str, link.get("href", ""))

            for keyword in submission_keywords:
                if keyword in link_text and href:
                    # Make absolute URL if relative
                    if not href.startswith("http"):
                        href = urljoin(conf.website_url, href)
                    return href

        # Strategy 3: Look for links with submission-related paths
        submission_paths = ["/submit", "/submission", "/paper", "/author", "/upload"]

        for link in soup.find_all("a", href=True):
            href = cast(str, link.get("href", ""))
            parsed = urlparse(href)
            for path in submission_paths:
                if path in parsed.path.lower():
                    if not href.startswith("http"):
                        href = urljoin(conf.website_url, href)
                    return href

        return None

    async def extract_author_guidelines_url(self, conf: Conference) -> str | None:
        """Extract author guidelines/formatting page URL.

        Args:
            conf: Conference with website_url populated

        Returns:
            Author guidelines URL if found, None otherwise
        """
        if not conf.website_url:
            return None

        content = await self.fetch_page(conf.website_url, cache_type="website")
        if not content:
            return None

        soup = self.parse_html(content)

        # Keywords for author guidelines
        guideline_keywords = [
            "author guidelines",
            "author instructions",
            "submission guidelines",
            "formatting",
            "paper format",
            "style guide",
            "template",
            "call for papers",
            "cfp",
        ]

        for link in soup.find_all("a", href=True):
            link_text = link.get_text(strip=True).lower()
            href = cast(str, link.get("href", ""))

            for keyword in guideline_keywords:
                if keyword in link_text and href:
                    if not href.startswith("http"):
                        href = urljoin(conf.website_url, href)
                    return href

        # Fallback: look for common guideline paths
        guideline_paths = [
            "/author",
            "/guidelines",
            "/instructions",
            "/format",
            "/cfp",
            "/call-for-papers",
        ]

        for link in soup.find_all("a", href=True):
            href = cast(str, link.get("href", ""))
            parsed = urlparse(href)
            for path in guideline_paths:
                if path in parsed.path.lower():
                    if not href.startswith("http"):
                        href = urljoin(conf.website_url, href)
                    return href

        return None

    async def fetch_author_guidelines_text(self, conf: Conference) -> str | None:
        """Fetch and extract text from author guidelines page.

        Args:
            conf: Conference with website_url populated

        Returns:
            Text content of author guidelines, None if not found
        """
        guidelines_url = await self.extract_author_guidelines_url(conf)

        # If no guidelines page found, try the main website
        url_to_fetch = guidelines_url or conf.website_url
        if not url_to_fetch:
            return None

        content = await self.fetch_page(url_to_fetch, cache_type="website")
        if not content:
            return None

        soup = self.parse_html(content)

        # Remove script and style elements
        for element in soup(["script", "style", "nav", "footer", "header"]):
            element.decompose()

        # Get text content
        text = soup.get_text(separator="\n", strip=True)

        # Clean up excessive whitespace
        lines = [line.strip() for line in text.split("\n") if line.strip()]
        text = "\n".join(lines)

        # Limit text length for Claude analysis
        return text[:10000] if len(text) > 10000 else text

    def extract_submission_url_from_cfp(self, cfp_text: str) -> str | None:
        """Extract submission URL from CFP text.

        Args:
            cfp_text: CFP text content

        Returns:
            Submission URL if found, None otherwise
        """
        if not cfp_text:
            return None

        # Look for URLs in text
        url_pattern = r"https?://[^\s<>\"\']+"

        for match in re.finditer(url_pattern, cfp_text):
            url = match.group()
            # Check if it's a submission system
            for domain in SUBMISSION_SYSTEMS.values():
                if domain in url:
                    return url

        return None
