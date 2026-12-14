# Changelog

All notable changes to WikiCFP Scanner will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.2.0] - Unreleased

### Fixed

- WikiCFP is fetched over HTTP: www.wikicfp.com does not serve HTTPS, so every
  fetch failed and every scan reported no conferences.
- Listing pages are parsed as WikiCFP lays them out (two rows per event), so
  names, deadlines, dates and locations are read; outer layout rows no longer
  produce phantom entries.
- A conference's website is taken from the event page's own link, not the
  first external link on the page (WikiCFP's iPhone app link).
- Deadlines are dates, not datetimes; filtering by deadline no longer raises
  `TypeError`. "When" ranges and bracketed secondary deadlines parse.
- CORE portal exports (no header row) are matched by acronym; the numeric ID
  column used to be mistaken for the acronym.
- JSON/CSV output is written straight to stdout instead of through Rich, which
  could wrap lines and interpret `[...]` as markup.
- `wikicfp mcp` on stdio no longer writes a banner to stdout.
- `download-core` exits non-zero when the download fails.

### Changed

- A missing or signed-out Claude Code CLI no longer aborts `scan`; results are
  ranked by deadline and CORE tier, with `relevance.analyzed: false`.
- Claude is called with the prompt on stdin, with tools disabled
  (`--tools ""`) and without saving sessions.
- `scan --output` defaults to `table` on a terminal and `json` when piped
  (`WIKICFP_OUTPUT` overrides). `list-categories` prints plain lines, or JSON
  when piped.
- Errors follow a documented contract: a JSON error object on stderr in JSON
  mode and exit codes 0-6 (see the CLI reference).
- Rate limiting is per host and shared across the whole run; retries only on
  429/5xx and connection errors, with backoff, jitter and `Retry-After`.
- User-Agent is `wikicfp-scanner/<version> (+https://github.com/dipankar/wikicfp-cli)`.
- `download-core` saves to `$XDG_DATA_HOME/wikicfp-scanner/core_rankings.csv`
  by default, which `scan` now reads; the old `./data/core_rankings.csv` is
  still used if present.
- Version is set in `pyproject.toml` (no longer derived from git tags).
- Removed the unused `aiolimiter` dependency.

### Added

- `scan` options `--no-ai`, `--model` (env `WIKICFP_CLAUDE_MODEL`),
  `--max-pages`, `--core-rankings` (env `WIKICFP_CORE_RANKINGS`); `--title` /
  `--abstract` can override what was extracted from `--pdf`.
- `wikicfp completions bash|zsh|fish`, `clear-cache --cache-dir`,
  `WIKICFP_CACHE_DIR`.
- JSON fields `conference_start`, `conference_end`, `categories`,
  `relevance.analyzed`.
- MCP `scan_conferences` shares the CLI pipeline and accepts `max_pages`,
  `model` and `no_ai`.
- Tests against saved WikiCFP pages and mocked HTTP.
- Comprehensive test suite with pytest and pytest-asyncio
- GitHub Actions CI/CD pipeline for linting, type checking, testing, and releases
- Type checking with mypy across the entire codebase
- Logging infrastructure with `--verbose` and `--quiet` CLI flags
- Security hardening: URL validation, CLAUDE_PATH validation
- MCP server subcommand (`wikicfp mcp`) for Model Context Protocol integration
- Required GA documents: SECURITY.md, CODE_OF_CONDUCT.md, issue templates, PR template
- CITATION.cff for academic citation metadata
- Makefile for common development tasks
- Pre-commit hooks configuration
- Ruff lint rules include bugbear, comprehensions, and simplification checks

## [0.1.0] - 2026-04-23

### Added

- **Core scanning functionality**
  - WikiCFP scraping with rate limiting
  - PDF text extraction with pdfplumber and pypdf
  - Claude AI integration for relevance analysis

- **CLI commands**
  - `wikicfp scan` - Main scanning command
  - `wikicfp list-categories` - Show available categories
  - `wikicfp download-core` - Download CORE rankings
  - `wikicfp clear-cache` - Clear cached data

- **Conference discovery**
  - 20 CS category support
  - Async scraping for performance
  - Conference website scraping for submission URLs
  - Submission system detection (EasyChair, CMT, OpenReview, etc.)

- **Ranking system**
  - Multi-factor scoring algorithm
  - Topic match (50%), deadline proximity (30%), CORE tier (20%)
  - CORE rankings lookup (A*, A, B, C)

- **Output formats**
  - Rich terminal tables with color
  - JSON export
  - CSV export

- **Caching**
  - Disk-based caching with diskcache
  - Configurable TTL per content type
  - Cache clearing command
