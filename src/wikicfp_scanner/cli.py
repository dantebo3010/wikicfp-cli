"""CLI entry point for WikiCFP Scanner."""

import asyncio
import logging
from importlib.metadata import version as get_version
from pathlib import Path

import click
import httpx
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from .analysis.claude_analyzer import ClaudeAnalyzer
from .cache.file_cache import FileCache
from .config import CS_CATEGORIES, Config
from .logging_config import setup_logging
from .models import Paper
from .output.formatters import OutputFormatter
from .pdf.extractor import PDFExtractor, create_paper_from_text
from .ranking.core_lookup import CORELookup
from .ranking.scorer import ConferenceScorer
from .scrapers.conference_site import ConferenceSiteScraper
from .scrapers.wikicfp import WikiCFPScraper

console = Console()
logger = logging.getLogger(__name__)


def _get_version() -> str:
    """Get package version from metadata."""
    try:
        return get_version("wikicfp-scanner")
    except Exception:
        return "unknown"


@click.group()
@click.version_option(version=_get_version())
@click.option(
    "--verbose", "-v", count=True, default=0, help="Increase verbosity (use -vv for debug)"
)
@click.option("--quiet", "-q", is_flag=True, help="Suppress non-critical output")
@click.pass_context
def main(ctx: click.Context, verbose: int, quiet: bool) -> None:
    """WikiCFP Conference Scanner - Find relevant conferences for your paper."""
    setup_logging(verbose=verbose, quiet=quiet)
    ctx.ensure_object(dict)
    ctx.obj["verbose"] = verbose
    ctx.obj["quiet"] = quiet


@main.command()
@click.option("--pdf", "-p", type=click.Path(exists=True), help="Path to paper PDF")
@click.option("--title", "-t", type=str, help="Paper title (if not using PDF)")
@click.option("--abstract", "-a", type=str, help="Paper abstract (if not using PDF)")
@click.option(
    "--categories", "-c", multiple=True, help="Specific categories to search (can repeat)"
)
@click.option("--limit", "-l", default=20, help="Maximum conferences to display")
@click.option(
    "--output",
    "-o",
    type=click.Choice(["table", "json", "csv"]),
    default="table",
    help="Output format",
)
@click.option("--cache-dir", type=click.Path(), help="Cache directory path")
@click.option("--no-cache", is_flag=True, help="Disable caching")
@click.option("--min-deadline-days", default=7, help="Minimum days until deadline")
@click.option("--max-deadline-days", default=120, help="Maximum days until deadline")
@click.option("--max-conferences", default=50, help="Maximum conferences to analyze in detail")
def scan(
    pdf: str | None,
    title: str | None,
    abstract: str | None,
    categories: tuple[str, ...],
    limit: int,
    output: str,
    cache_dir: str | None,
    no_cache: bool,
    min_deadline_days: int,
    max_deadline_days: int,
    max_conferences: int,
) -> None:
    """Scan WikiCFP for conferences matching your paper."""
    # Validate input
    if not pdf and not (title and abstract):
        raise click.UsageError("Provide either --pdf or both --title and --abstract")

    # Load configuration
    config = Config()
    config.ranking.min_deadline_days = min_deadline_days
    config.ranking.max_deadline_days = max_deadline_days

    if cache_dir:
        config.cache.cache_dir = Path(cache_dir)

    logger.info("Starting scan with categories: %s", categories or "default")

    # Extract paper
    if pdf:
        console.print(f"[bold]Extracting text from:[/] {pdf}")
        try:
            extractor = PDFExtractor()
            paper = extractor.extract(pdf)
            console.print(f"[green]Title:[/] {paper.title}")
            console.print(f"[green]Abstract:[/] {paper.abstract[:200]}...")
        except Exception as e:
            logger.exception("Failed to extract PDF: %s", pdf)
            raise click.ClickException(f"Failed to extract PDF: {e}") from e
    else:
        paper = create_paper_from_text(title or "", abstract or "")
        console.print(f"[green]Title:[/] {paper.title}")

    # Run async scraping
    categories_list = list(categories) if categories else None

    try:
        asyncio.run(
            _async_scan(
                config=config,
                paper=paper,
                categories=categories_list,
                limit=limit,
                output_format=output,
                use_cache=not no_cache,
                max_conferences=max_conferences,
            )
        )
    except Exception as e:
        logger.exception("Scan failed")
        raise click.ClickException(f"Scan failed: {e}") from e


async def _async_scan(
    config: Config,
    paper: Paper,
    categories: list[str] | None,
    limit: int,
    output_format: str,
    use_cache: bool,
    max_conferences: int,
) -> None:
    """Async scanning workflow."""
    # Initialize components
    cache = FileCache(config.cache) if use_cache else None
    formatter = OutputFormatter()

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console,
    ) as progress:
        # Step 1: Scrape WikiCFP
        task = progress.add_task("[cyan]Scraping WikiCFP...", total=None)

        async with WikiCFPScraper(config.scraper, cache) as scraper:
            conferences = []
            async for conf in scraper.scrape_all_categories(categories):
                conferences.append(conf)
                progress.update(task, description=f"[cyan]Found {len(conferences)} conferences...")

        progress.update(task, description=f"[green]Found {len(conferences)} conferences")
        logger.info("Found %d conferences from WikiCFP", len(conferences))

        if not conferences:
            console.print("[yellow]No conferences found. Try different categories.[/]")
            return

        # Step 2: Get detailed CFP info (including deadlines) for conferences
        # Note: Listing pages don't have submission deadlines, only detail pages do
        task = progress.add_task(
            "[cyan]Fetching CFP details...",
            total=min(len(conferences), max_conferences),
        )

        async with WikiCFPScraper(config.scraper, cache) as scraper:
            detailed = []
            for conf in conferences[:max_conferences]:
                conf = await scraper.get_conference_details(conf)
                detailed.append(conf)
                progress.update(task, advance=1)

        logger.info("Fetched details for %d conferences", len(detailed))

        # Step 3: Filter by valid deadlines (now that we have them)
        scorer = ConferenceScorer(config.ranking, CORELookup(config.core_rankings_path))
        valid_conferences = scorer.filter_by_deadline(detailed)

        console.print(f"[yellow]{len(valid_conferences)} conferences with valid deadlines[/]")
        logger.info("%d conferences with valid deadlines", len(valid_conferences))

        if not valid_conferences:
            console.print(
                "[yellow]No conferences with deadlines in range. "
                "Try adjusting --min-deadline-days or --max-deadline-days.[/]"
            )
            return

        detailed = valid_conferences

        # Step 4: Extract submission URLs and formatting
        task = progress.add_task("[cyan]Extracting submission info...", total=len(detailed))

        async with ConferenceSiteScraper(config.scraper, cache) as site_scraper:
            analyzer = ClaudeAnalyzer(config)

            for conf in detailed:
                # Try to get submission URL
                if conf.website_url:
                    conf.submission_url = await site_scraper.extract_submission_url(conf)

                    # Get formatting info
                    guidelines_text = await site_scraper.fetch_author_guidelines_text(conf)
                    if guidelines_text:
                        conf.formatting = analyzer.extract_formatting(guidelines_text)

                # Fallback: check CFP text for submission URL
                if not conf.submission_url and conf.cfp_text:
                    conf.submission_url = site_scraper.extract_submission_url_from_cfp(
                        conf.cfp_text
                    )

                progress.update(task, advance=1)

        # Step 5: Analyze relevance with Claude
        task = progress.add_task("[cyan]Analyzing relevance with Claude...", total=len(detailed))

        analyzer = ClaudeAnalyzer(config)
        relevance_scores = {}

        for conf in detailed:
            score = analyzer.analyze_relevance(paper, conf)
            relevance_scores[conf.event_id] = score
            progress.update(task, advance=1)

        # Step 6: Rank conferences
        progress.add_task("[cyan]Computing rankings...", total=None)

        core_lookup = CORELookup(config.core_rankings_path)
        scorer = ConferenceScorer(config.ranking, core_lookup)

        ranked = scorer.rank_conferences(detailed, relevance_scores)
        logger.info("Ranked %d conferences", len(ranked))

    # Output results
    console.print("\n")

    if output_format == "table":
        formatter.format_table(ranked, limit)
    elif output_format == "json":
        console.print(formatter.format_json(ranked[:limit]))
    elif output_format == "csv":
        console.print(formatter.format_csv(ranked[:limit]))


@main.command()
@click.option("--output", "-o", type=click.Path(), required=True, help="Output CSV path")
def download_core(output: str) -> None:
    """Download CORE rankings CSV for local lookup."""
    expected_domain = "portal.core.edu.au"
    url = f"https://{expected_domain}/conf-ranks/?search=&by=all&sort=arank&page=1&do=Export"

    console.print("[cyan]Downloading CORE rankings...")
    console.print(f"[dim]Note: This may require manual download from {url}[/]")
    console.print("[dim]Visit https://portal.core.edu.au/conf-ranks/ and click Export[/]")

    try:
        response = httpx.get(url, follow_redirects=True, timeout=60)
        response.raise_for_status()

        # Validate the resolved URL is from the expected domain
        resolved_url = str(response.url)
        if expected_domain not in resolved_url:
            logger.error("Unexpected redirect to %s", resolved_url)
            raise click.ClickException(f"Unexpected redirect to non-trusted domain: {resolved_url}")

        out_path = Path(output).resolve()
        out_path.write_text(response.text)
        console.print(f"[green]Saved to {output}[/]")
        logger.info("CORE rankings saved to %s", out_path)

    except httpx.HTTPError as e:
        logger.error("Failed to download CORE rankings: %s", e)
        console.print(f"[yellow]Automatic download failed: {e}[/]")
        console.print(
            "[yellow]Please manually download from https://portal.core.edu.au/conf-ranks/[/]"
        )
        console.print(f"[yellow]And save to: {output}[/]")


@main.command()
def list_categories() -> None:
    """List available CS categories."""
    console.print("[bold]Available CS Categories:[/]\n")
    for cat in CS_CATEGORIES:
        console.print(f"  - {cat}")


@main.command()
def clear_cache() -> None:
    """Clear the cache directory."""
    config = Config()
    cache = FileCache(config.cache)
    cache.clear()
    console.print("[green]Cache cleared.[/]")
    logger.info("Cache cleared at %s", config.cache.cache_dir)


@main.command()
@click.option(
    "--transport",
    type=click.Choice(["stdio", "http"]),
    default="stdio",
    help="MCP transport protocol",
)
@click.option("--port", default=8080, help="HTTP port (only used with --transport http)")
@click.option("--host", default="127.0.0.1", help="HTTP host (only used with --transport http)")
def mcp(transport: str, port: int, host: str) -> None:
    """Start the Model Context Protocol (MCP) server."""
    try:
        from .mcp_server import create_mcp_server
    except ImportError as exc:
        raise click.ClickException(
            "MCP support is not installed. Run: pip install wikicfp-scanner[mcp]"
        ) from exc

    server = create_mcp_server()

    if transport == "stdio":
        console.print("[green]Starting MCP server on stdio...[/]")
        server.run(transport="stdio")
    else:
        console.print(f"[green]Starting MCP server on http://{host}:{port}[/]")
        server.run(transport="streamable-http", host=host, port=port)


if __name__ == "__main__":
    main()
