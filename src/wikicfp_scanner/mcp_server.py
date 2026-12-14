"""MCP server for WikiCFP Scanner."""

import json
import logging
from typing import Any, cast

from .cache.file_cache import FileCache
from .config import CS_CATEGORIES, Config
from .errors import FETCH_FAILURE_EXITS, ScannerError
from .models import Conference
from .output.formatters import OutputFormatter
from .pipeline import load_paper, run_scan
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
        max_pages: int = 1,
        model: str | None = None,
        no_ai: bool = False,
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
            max_pages: Listing pages to read per category (20 events each).
            model: Claude model alias or id for relevance (default "sonnet").
            no_ai: Skip Claude and rank by deadline and CORE tier only.

        Returns:
            JSON or CSV string with ranked conference recommendations, or
            {"error": {"code", "message", "hint"}} on failure.
        """
        config = Config()
        config.ranking.min_deadline_days = min_deadline_days
        config.ranking.max_deadline_days = max_deadline_days
        if model:
            config.claude_model = model
        if no_ai:
            config.use_claude = False

        try:
            paper = load_paper(pdf_path, title, abstract)
            result = await run_scan(
                config,
                paper,
                categories=categories,
                max_conferences=max_conferences,
                max_pages=max_pages,
            )
        except ScannerError as e:
            return json.dumps(e.to_dict())
        except Exception as e:
            logger.exception("Scan failed")
            return json.dumps(ScannerError("internal_error", f"Scan failed: {e}").to_dict())

        formatter = OutputFormatter()
        if output_format == "csv":
            return formatter.format_csv(result.ranked[:limit])
        return formatter.format_json(result.ranked[:limit])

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
                failure = scraper.last_failure
                if failure is not None:
                    code, exit_code = FETCH_FAILURE_EXITS.get(failure.kind, ("upstream_error", 1))
                    return json.dumps(
                        ScannerError(
                            code,
                            f"Could not fetch WikiCFP event {event_id}: {failure.message}",
                            exit_code=exit_code,
                        ).to_dict()
                    )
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
            return json.dumps(
                ScannerError("upstream_error", f"Failed to fetch details: {e}").to_dict()
            )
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
