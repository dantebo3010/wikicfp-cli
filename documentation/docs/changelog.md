# Changelog

All notable changes to WikiCFP Scanner will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Planned

- Unit tests for core modules
- GitHub Actions CI/CD pipeline
- arXiv URL support for paper input

---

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

### Dependencies

```
click >= 8.1.0
httpx >= 0.27.0
beautifulsoup4 >= 4.12.0
lxml >= 5.0.0
pdfplumber >= 0.11.0
pypdf >= 4.0.0
aiolimiter >= 1.1.0
rich >= 13.0.0
pydantic >= 2.0.0
diskcache >= 5.6.0
```

### Development Dependencies

```
pytest >= 8.0.0
pytest-asyncio >= 0.23.0
ruff >= 0.3.0
```

---

## Version History

| Version | Date | Highlights |
|---------|------|------------|
| 0.1.0 | 2024 | Initial release |

---

## Upgrade Guide

### Upgrading to 0.1.0

This is the initial release. No upgrade steps required.

### Future Upgrades

For future versions, upgrade with:

```bash
# Using uv
uv tool upgrade wikicfp-scanner

# Using pip
pip install --upgrade wikicfp-scanner
```

Always check the changelog for breaking changes before upgrading.
