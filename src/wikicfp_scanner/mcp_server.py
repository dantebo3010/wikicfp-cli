"""MCP server for WikiCFP Scanner."""

import json
import logging
from typing import Any, cast

from .analysis.claude_analyzer import ClaudeAnalyzer
from .cache.file_cache import FileCache
from .config import CS_CATEGORIES, Config
from .models import Conference
from .output.formatters import OutputFormatter
from .pdf.extractor import PDFExtractor, create_paper_from_text
from .ranking.core_lookup import CORELookup
from .ranking.scorer import ConferenceScorer
from .scrapers.conference_site import ConferenceSiteScraper
from .scrapers.wikicfp import WikiCFPScraper

logger = logging.getLogger(__name__)


def create_mcp_server() -> Any:
    """Create and configure the MCP server.

    Returns:
        FastMCP server instance.
    """
    try:
        from mcp.server.fastmcp import FastMCP
    except ImportError as exc:
        raise ImportError(
            "MCP support requires the 'mcp' package. Install with: pip install wikicfp-scanner[mcp]"
        ) from exc

    mcp = FastMCP("WikiCFP Scanner")

    @mcp.tool()
    async def scan_conferences(
        pdf_path: str | None = None,
        title: str | None = None,
        abstract: str | None = None,
        categories: list[str] | None = None,
        limit: int = 20,
        output_format: str = "json",
        min_deadline_days: int = 7,
        max_deadline_days: int = 120,
        max_conferences: int = 50,
    ) -> str:
        """Scan WikiCFP for conferences matching a research paper.

        Args:
            pdf_path: Optional path to a PDF file containing the paper.
            title: Paper title (if not using PDF).
            abstract: Paper abstract (if not using PDF).
            categories: Optional list of CS categories to search.
            limit: Maximum number of conferences to return.
            output_format: Output format — "json" or "csv".
            min_deadline_days: Minimum days until deadline.
            max_deadline_days: Maximum days until deadline.
            max_conferences: Maximum conferences to analyze in detail.

        Returns:
            JSON or CSV string with ranked conference recommendations.
        """
        if not pdf_path and not (title and abstract):
            return json.dumps({"error": "Provide either pdf_path or both title and abstract"})

        config = Config()
        config.ranking.min_deadline_days = min_deadline_days
        config.ranking.max_deadline_days = max_deadline_days

        # Extract paper
        if pdf_path:
            try:
                extractor = PDFExtractor()
                paper = extractor.extract(pdf_path)
            except Exception as e:
                logger.exception("Failed to extract PDF: %s", pdf_path)
                return json.dumps({"error": f"Failed to extract PDF: {e}"})
        else:
            paper = create_paper_from_text(title or "", abstract or "")

        # Run scan
        cache = FileCache(config.cache)
        formatter = OutputFormatter()

        try:
            async with WikiCFPScraper(config.scraper, cache) as scraper:
                conferences = []
                async for conf in scraper.scrape_all_categories(categories):
                    conferences.append(conf)

            if not conferences:
                return json.dumps({"message": "No conferences found", "results": []})

            # Get details
            async with WikiCFPScraper(config.scraper, cache) as scraper:
                detailed = []
                for conf in conferences[:max_conferences]:
                    detailed.append(await scraper.get_conference_details(conf))

            # Filter by deadline
            scorer = ConferenceScorer(config.ranking, CORELookup(config.core_rankings_path))
            valid_conferences = scorer.filter_by_deadline(detailed)

            if not valid_conferences:
                return json.dumps({"message": "No conferences with valid deadlines", "results": []})

            # Extract submission info
            async with ConferenceSiteScraper(config.scraper, cache) as site_scraper:
                analyzer = ClaudeAnalyzer(config)
                for conf in valid_conferences:
                    if conf.website_url:
                        conf.submission_url = await site_scraper.extract_submission_url(conf)
                        guidelines = await site_scraper.fetch_author_guidelines_text(conf)
                        if guidelines:
                            conf.formatting = analyzer.extract_formatting(guidelines)
                    if not conf.submission_url and conf.cfp_text:
                        conf.submission_url = site_scraper.extract_submission_url_from_cfp(
                            conf.cfp_text
                        )

            # Analyze relevance
            analyzer = ClaudeAnalyzer(config)
            relevance_scores = {}
            for conf in valid_conferences:
                relevance_scores[conf.event_id] = analyzer.analyze_relevance(paper, conf)

            # Rank
            core_lookup = CORELookup(config.core_rankings_path)
            scorer = ConferenceScorer(config.ranking, core_lookup)
            ranked = scorer.rank_conferences(valid_conferences, relevance_scores)

            if output_format == "csv":
                return formatter.format_csv(ranked[:limit])
            else:
                return formatter.format_json(ranked[:limit])

        except Exception as e:
            logger.exception("Scan failed")
            return json.dumps({"error": f"Scan failed: {e}"})
        finally:
            cache.close()

    @mcp.tool()
    def list_categories() -> list[str]:
        """Return the list of available CS categories."""
        return CS_CATEGORIES

    @mcp.tool()
    async def get_conference_details(event_id: int) -> str:
        """Fetch detailed CFP information for a single conference.

        Args:
            event_id: WikiCFP event ID.

        Returns:
            JSON string with conference details.
        """
        config = Config()
        cache = FileCache(config.cache)

        try:
            async with WikiCFPScraper(config.scraper, cache) as scraper:
                # Create a minimal conference object to fetch details
                conf = Conference(
                    event_id=event_id,
                    name="",
                    acronym="",
                    wikicfp_url=f"{scraper.EVENT_URL}{event_id}",
                )
                detailed = await scraper.get_conference_details(conf)
                return json.dumps(
                    {
                        "event_id": detailed.event_id,
                        "name": detailed.name,
                        "acronym": detailed.acronym,
                        "website_url": detailed.website_url,
                        "submission_deadline": (
                            detailed.submission_deadline.isoformat()
                            if detailed.submission_deadline
                            else None
                        ),
                        "notification_date": (
                            detailed.notification_date.isoformat()
                            if detailed.notification_date
                            else None
                        ),
                        "conference_start": (
                            detailed.conference_start.isoformat()
                            if detailed.conference_start
                            else None
                        ),
                        "conference_end": (
                            detailed.conference_end.isoformat() if detailed.conference_end else None
                        ),
                        "location": detailed.location,
                        "topics": detailed.topics,
                        "cfp_text": detailed.cfp_text,
                    },
                    indent=2,
                )
        except Exception as e:
            logger.exception("Failed to fetch conference details for event %d", event_id)
            return json.dumps({"error": f"Failed to fetch details: {e}"})
        finally:
            cache.close()

    @mcp.resource("conference://{event_id}")
    async def get_conference_resource(event_id: str) -> str:
        """Return structured conference data by ID.

        Args:
            event_id: WikiCFP event ID as a string.

        Returns:
            JSON string with conference details.
        """
        return cast(str, await get_conference_details(int(event_id)))

    @mcp.prompt()
    def conference_recommendation_paper(
        pdf_path: str | None = None,
        title: str | None = None,
        abstract: str | None = None,
    ) -> str:
        """Generate a prompt for conference recommendations.

        Args:
            pdf_path: Optional path to the paper PDF.
            title: Paper title.
            abstract: Paper abstract.

        Returns:
            A prompt template string.
        """
        paper_info = ""
        if pdf_path:
            paper_info = f"I have a research paper at {pdf_path}."
        elif title and abstract:
            paper_info = (
                f"I have a research paper titled '{title}' "
                f"with the following abstract: {abstract[:500]}"
            )
        else:
            paper_info = "I have a research paper."

        return (
            f"{paper_info}\n\n"
            "Please use the WikiCFP Scanner to find the most relevant "
            "academic conferences for this paper. Consider the paper's "
            "topic, submission deadlines, and conference quality."
        )

    return mcp
