"""CLI entry point for WikiCFP Scanner."""

import asyncio
from pathlib import Path
from typing import Optional

import click
import httpx
from rich.console import Console
from rich.progress import Progress, SpinnerColumn, TextColumn

from .analysis.claude_analyzer import ClaudeAnalyzer
from .cache.file_cache import FileCache
from .config import CS_CATEGORIES, CacheConfig, Config
from .models import Paper
from .output.formatters import OutputFormatter
from .pdf.extractor import PDFExtractor, create_paper_from_text
from .ranking.core_lookup import CORELookup
from .ranking.scorer import ConferenceScorer
from .scrapers.conference_site import ConferenceSiteScraper
from .scrapers.wikicfp import WikiCFPScraper

console = Console()


@click.group()
@click.version_option(version="0.1.0")
def main():
    """WikiCFP Conference Scanner - Find relevant conferences for your paper."""
    pass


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
@click.option(
    "--max-conferences", default=50, help="Maximum conferences to analyze in detail"
)
def scan(
    pdf: Optional[str],
    title: Optional[str],
    abstract: Optional[str],
    categories: tuple[str],
    limit: int,
    output: str,
    cache_dir: Optional[str],
    no_cache: bool,
    min_deadline_days: int,
    max_deadline_days: int,
    max_conferences: int,
):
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

    # Extract paper
    if pdf:
        console.print(f"[bold]Extracting text from:[/] {pdf}")
        try:
            extractor = PDFExtractor()
            paper = extractor.extract(pdf)
            console.print(f"[green]Title:[/] {paper.title}")
            console.print(f"[green]Abstract:[/] {paper.abstract[:200]}...")
        except Exception as e:
            raise click.ClickException(f"Failed to extract PDF: {e}")
    else:
        paper = create_paper_from_text(title, abstract)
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
        raise click.ClickException(f"Scan failed: {e}")


async def _async_scan(
    config: Config,
    paper: Paper,
    categories: Optional[list[str]],
    limit: int,
    output_format: str,
    use_cache: bool,
    max_conferences: int,
):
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
                progress.update(
                    task, description=f"[cyan]Found {len(conferences)} conferences..."
                )

        progress.update(task, description=f"[green]Found {len(conferences)} conferences")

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

        # Step 3: Filter by valid deadlines (now that we have them)
        scorer = ConferenceScorer(config.ranking, CORELookup(config.core_rankings_path))
        valid_conferences = scorer.filter_by_deadline(detailed)

        console.print(f"[yellow]{len(valid_conferences)} conferences with valid deadlines[/]")

        if not valid_conferences:
            console.print(
                "[yellow]No conferences with deadlines in range. "
                "Try adjusting --min-deadline-days or --max-deadline-days.[/]"
            )
            return

        detailed = valid_conferences

        # Step 4: Extract submission URLs and formatting
        task = progress.add_task(
            "[cyan]Extracting submission info...", total=len(detailed)
        )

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
        task = progress.add_task(
            "[cyan]Analyzing relevance with Claude...", total=len(detailed)
        )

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

    # Output results
    console.print("\n")

    if output_format == "table":
        formatter.format_table(ranked, limit)
    elif output_format == "json":
        console.print(formatter.format_json(ranked[:limit]))
    elif output_format == "csv":
        console.print(formatter.format_csv(ranked[:limit]))


@main.command()
@click.option(
    "--output", "-o", type=click.Path(), required=True, help="Output CSV path"
)
def download_core(output: str):
    """Download CORE rankings CSV for local lookup."""
    url = "https://portal.core.edu.au/conf-ranks/?search=&by=all&sort=arank&page=1&do=Export"

    console.print(f"[cyan]Downloading CORE rankings...")
    console.print(f"[dim]Note: This may require manual download from {url}[/]")
    console.print(
        "[dim]Visit https://portal.core.edu.au/conf-ranks/ and click Export[/]"
    )

    try:
        response = httpx.get(url, follow_redirects=True, timeout=60)
        response.raise_for_status()

        Path(output).write_text(response.text)
        console.print(f"[green]Saved to {output}[/]")

    except httpx.HTTPError as e:
        console.print(f"[yellow]Automatic download failed: {e}[/]")
        console.print(
            "[yellow]Please manually download from https://portal.core.edu.au/conf-ranks/[/]"
        )
        console.print(f"[yellow]And save to: {output}[/]")


@main.command()
def list_categories():
    """List available CS categories."""
    console.print("[bold]Available CS Categories:[/]\n")
    for cat in CS_CATEGORIES:
        console.print(f"  - {cat}")


@main.command()
def clear_cache():
    """Clear the cache directory."""
    config = Config()
    cache = FileCache(config.cache)
    cache.clear()
    console.print("[green]Cache cleared.[/]")


if __name__ == "__main__":
    main()
