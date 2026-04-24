# Changelog

All notable changes to WikiCFP Scanner will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- Comprehensive test suite with pytest and pytest-asyncio
- GitHub Actions CI/CD pipeline for linting, type checking, testing, and releases
- Type checking with mypy across the entire codebase
- Logging infrastructure with `--verbose` and `--quiet` CLI flags
- Security hardening: HTTPS for WikiCFP, URL validation, CLAUDE_PATH validation
- MCP server subcommand (`wikicfp mcp`) for Model Context Protocol integration
- Required GA documents: SECURITY.md, CODE_OF_CONDUCT.md, issue templates, PR template
- CITATION.cff for academic citation metadata
- Makefile for common development tasks
- Pre-commit hooks configuration

### Changed

- Migrated version management to hatch-vcs (derived from git tags)
- Updated ruff lint rules to include bugbear, comprehensions, and simplification checks

## [0.1.0] - 2024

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
