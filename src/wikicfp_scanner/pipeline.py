"""The scan pipeline, shared by the CLI and the MCP server."""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path

from .analysis.claude_analyzer import ClaudeAnalyzer
from .cache.file_cache import FileCache
from .config import Config
from .errors import EXIT_ERROR, FETCH_FAILURE_EXITS, ScannerError
from .models import Conference, Paper, RankedConference, RelevanceScore
from .pdf.extractor import PDFExtractor, create_paper_from_text
from .ranking.core_lookup import CORELookup
from .ranking.scorer import ConferenceScorer
from .scrapers.conference_site import ConferenceSiteScraper
from .scrapers.wikicfp import WikiCFPScraper

logger = logging.getLogger(__name__)

# progress(stage, done, total) - total is None for indeterminate stages.
ProgressCallback = Callable[[str, int, int | None], None]


@dataclass
class ScanResult:
    ranked: list[RankedConference]
    found: int = 0
    in_range: int = 0
    claude_used: bool = False
    warnings: list[str] = field(default_factory=list)


def load_paper(
    pdf: str | Path | None,
    title: str | None,
    abstract: str | None,
) -> Paper:
    """Build the Paper from a PDF and/or explicit title and abstract.

    Explicit ``title``/``abstract`` override what was extracted from the PDF.

    Raises:
        ScannerError: ``usage_error``, ``pdf_not_found``, ``pdf_unreadable`` or
            ``pdf_no_text``.
    """
    if not pdf and not (title and abstract):
        raise ScannerError(
            "usage_error",
            "Provide either --pdf or both --title and --abstract",
            exit_code=2,
        )
    if not pdf:
        return create_paper_from_text(title or "", abstract or "")

    path = Path(pdf)
    if not path.is_file():
        raise ScannerError(
            "pdf_not_found", f"PDF not found: {path}", "Check the --pdf path.", exit_code=4
        )
    try:
        paper = PDFExtractor().extract(path)
    except Exception as e:
        logger.debug("PDF extraction failed", exc_info=True)
        raise ScannerError(
            "pdf_unreadable",
            f"Could not read PDF {path}: {e}",
            "Check the file is a valid, unencrypted PDF, or pass --title and --abstract.",
            exit_code=EXIT_ERROR,
        ) from e

    if title:
        paper.title = title
    if abstract:
        paper.abstract = abstract
    if not paper.abstract and not (paper.full_text or "").strip():
        raise ScannerError(
            "pdf_no_text",
            f"No text could be extracted from {path} (scanned or image-only PDF?)",
            "Pass --title and --abstract, or OCR the PDF first.",
            exit_code=EXIT_ERROR,
        )
    if not paper.abstract:
        logger.warning("No abstract found in %s; using the first page text", path)
        paper.abstract = (paper.full_text or "")[:1500]
    return paper


def _noop(stage: str, done: int, total: int | None) -> None:
    return None


async def run_scan(
    config: Config,
    paper: Paper,
    categories: list[str] | None = None,
    use_cache: bool = True,
    max_conferences: int = 50,
    max_pages: int = 1,
    progress: ProgressCallback = _noop,
) -> ScanResult:
    """Scrape WikiCFP, filter by deadline, enrich, analyze and rank.

    Raises:
        ScannerError: when no listing page could be fetched at all (network,
            rate limit) - an empty result is not an error.
    """
    cache = FileCache(config.cache) if use_cache else None
    try:
        return await _run_scan(
            config, paper, categories, cache, max_conferences, max_pages, progress
        )
    finally:
        if cache:
            cache.close()


async def _run_scan(
    config: Config,
    paper: Paper,
    categories: list[str] | None,
    cache: FileCache | None,
    max_conferences: int,
    max_pages: int,
    progress: ProgressCallback,
) -> ScanResult:
    today = date.today()
    min_days = config.ranking.min_deadline_days
    max_days = config.ranking.max_deadline_days
    result = ScanResult(ranked=[])

    analyzer = ClaudeAnalyzer(config)
    result.claude_used = analyzer.available
    if not analyzer.available:
        result.warnings.append(
            f"Relevance analysis skipped ({analyzer.unavailable_reason}); "
            "ranking uses deadline and CORE tier only."
        )

    core_lookup = CORELookup(config.core_rankings_path)
    if not core_lookup.is_loaded:
        result.warnings.append(
            f"No CORE rankings at {config.core_rankings_path}; all conferences count as "
            "unranked. Run 'wikicfp download-core' or set WIKICFP_CORE_RANKINGS."
        )
    scorer = ConferenceScorer(config.ranking, core_lookup)

    # 1. Listings. WikiCFP orders by deadline, newest first, so paging can stop
    #    once deadlines fall before today + min_days.
    conferences: list[Conference] = []
    async with WikiCFPScraper(config.scraper, cache) as scraper:
        async for conf in scraper.scrape_all_categories(
            categories, max_pages=max_pages, stop_before=today + timedelta(days=min_days)
        ):
            conferences.append(conf)
            progress("listing", len(conferences), None)
        if scraper.listing_requests and scraper.listing_failures == scraper.listing_requests:
            failure = scraper.last_failure
            code, exit_code = FETCH_FAILURE_EXITS.get(
                failure.kind if failure else "http", ("upstream_error", EXIT_ERROR)
            )
            raise ScannerError(
                code,
                f"Could not fetch any WikiCFP listing: {failure.message if failure else '?'}",
                "Check your connection and try again later; WikiCFP may be down or rate limiting.",
                exit_code=exit_code,
            )
    result.found = len(conferences)

    # 2. Skip conferences whose listed deadline is already outside the window,
    #    so we don't fetch their detail pages.
    def listing_in_range(conf: Conference) -> bool:
        if conf.submission_deadline is None:
            return True
        days = (conf.submission_deadline - today).days
        return min_days <= days <= max_days

    candidates = [c for c in conferences if listing_in_range(c)][:max_conferences]

    # 3. Detail pages (authoritative deadline, CFP text, website).
    async with WikiCFPScraper(config.scraper, cache) as scraper:
        for i, conf in enumerate(candidates, 1):
            await scraper.get_conference_details(conf)
            progress("details", i, len(candidates))

    valid = scorer.filter_by_deadline(candidates)
    result.in_range = len(valid)
    if not valid:
        return result

    # 4. Submission links and formatting from conference sites.
    async with ConferenceSiteScraper(config.scraper, cache) as site_scraper:
        for i, conf in enumerate(valid, 1):
            if conf.website_url:
                conf.submission_url = await site_scraper.extract_submission_url(conf)
                if analyzer.available:
                    guidelines = await site_scraper.fetch_author_guidelines_text(conf)
                    if guidelines:
                        conf.formatting = analyzer.extract_formatting(guidelines)
            if not conf.submission_url and conf.cfp_text:
                conf.submission_url = site_scraper.extract_submission_url_from_cfp(conf.cfp_text)
            progress("sites", i, len(valid))

    # 5. Relevance.
    scores: dict[int, RelevanceScore] = {}
    for i, conf in enumerate(valid, 1):
        scores[conf.event_id] = analyzer.analyze_relevance(paper, conf)
        progress("relevance", i, len(valid))
    if result.claude_used and not analyzer.available:
        result.warnings.append(f"Claude analysis stopped early: {analyzer.unavailable_reason}")

    # 6. Rank.
    result.ranked = scorer.rank_conferences(valid, scores)
    return result
