# Architecture

Technical overview of WikiCFP Scanner's design and components.

## High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                          CLI Layer                               │
│                      (cli.py / Click)                            │
└─────────────────────────────────────────────────────────────────┘
                               │
         ┌─────────────────────┼─────────────────────┐
         ▼                     ▼                     ▼
┌─────────────────┐   ┌─────────────────┐   ┌─────────────────┐
│  PDF Extractor  │   │    Scrapers     │   │ Claude Analyzer │
│  (pdfplumber)   │   │  (httpx/async)  │   │  (subprocess)   │
└─────────────────┘   └─────────────────┘   └─────────────────┘
         │                     │                     │
         ▼                     ▼                     ▼
┌─────────────────────────────────────────────────────────────────┐
│                        Data Models                               │
│            (Paper, Conference, RelevanceScore, etc.)             │
└─────────────────────────────────────────────────────────────────┘
         │                     │                     │
         ▼                     ▼                     ▼
┌─────────────────┐   ┌─────────────────┐   ┌─────────────────┐
│     Ranking     │   │      Cache      │   │     Output      │
│    (scorer)     │   │   (diskcache)   │   │   (Rich/JSON)   │
└─────────────────┘   └─────────────────┘   └─────────────────┘
```

## Module Structure

```
src/wikicfp_scanner/
├── __init__.py          # Package initialization
├── cli.py               # CLI entry point (Click)
├── config.py            # Configuration dataclasses
├── models.py            # Pydantic data models
├── analysis/
│   ├── __init__.py
│   └── claude_analyzer.py   # Claude AI integration
├── cache/
│   ├── __init__.py
│   └── file_cache.py        # Disk-based caching
├── output/
│   ├── __init__.py
│   └── formatters.py        # Output formatting
├── pdf/
│   ├── __init__.py
│   └── extractor.py         # PDF text extraction
├── ranking/
│   ├── __init__.py
│   ├── scorer.py            # Combined ranking algorithm
│   └── core_lookup.py       # CORE rankings lookup
└── scrapers/
    ├── __init__.py
    ├── base.py              # Base scraper with rate limiting
    ├── wikicfp.py           # WikiCFP scraper
    └── conference_site.py   # Conference website scraper
```

## Core Components

### CLI Layer (`cli.py`)

- Built with [Click](https://click.palletsprojects.com/)
- Defines commands: `scan`, `list-categories`, `download-core`, `clear-cache`
- Handles argument parsing and validation
- Orchestrates the scanning workflow

### PDF Extractor (`pdf/extractor.py`)

Extracts structured content from research papers:

- **Primary**: pdfplumber (layout-aware extraction)
- **Fallback**: pypdf (simpler extraction)
- Extracts: title, abstract, keywords, full text
- Handles various academic paper formats

### Scrapers (`scrapers/`)

Async web scraping with rate limiting:

#### WikiCFPScraper (`wikicfp.py`)

- Scrapes conference listings from WikiCFP.com
- Parses category pages with BeautifulSoup
- Extracts conference details from event pages
- Handles multiple date formats
- Extracts topics from CFP text

#### ConferenceSiteScraper (`conference_site.py`)

- Extracts submission URLs from conference websites
- Detects submission systems (EasyChair, CMT, OpenReview, etc.)
- Fetches author guidelines pages
- Extracts formatting requirements

#### BaseScraper (`base.py`)

- Async HTTP client using httpx
- Per-host rate limiting (one request per 5 seconds per host, shared across scraper instances)
- Retries on 429/5xx, connection errors and timeouts, with exponential backoff, jitter and `Retry-After`
- Integrated caching layer (diskcache, per-type TTLs)
- User-Agent `wikicfp-scanner/<version> (+repo URL)`
- Records why a fetch failed (`last_failure`), which the CLI maps to exit codes

### Claude Analyzer (`analysis/claude_analyzer.py`)

AI-powered analysis using Claude:

- **Relevance Analysis**: Analyzes paper-conference fit
  - Uses Claude Sonnet for accuracy
  - Returns topic_match score (0.0-1.0)
  - Provides reasoning and matched topics

- **Formatting Extraction**: Parses author guidelines
  - Uses Claude Haiku for speed
  - Extracts template type and page limits

- Subprocess integration with Claude CLI
- JSON response parsing with fallbacks

### Ranking System (`ranking/`)

#### ConferenceScorer (`scorer.py`)

Multi-factor ranking algorithm:

| Factor | Weight | Calculation |
|--------|--------|-------------|
| Topic Match | 50% | Claude's relevance score (0.0-1.0) |
| Deadline | 30% | Bell curve around 30 days |
| CORE Tier | 20% | A*=1.0, A=0.8, B=0.5, C=0.3, Unranked=0.1 |

```python
combined_score = (
    topic_weight * topic_match +
    deadline_weight * deadline_score +
    tier_weight * tier_score
)
```

#### CORELookup (`core_lookup.py`)

- Loads rankings from CORE portal CSV
- Indexes by acronym and name
- Handles year suffixes and variations
- Returns ranking tier (A*, A, B, C, or Unranked)

### Cache System (`cache/file_cache.py`)

Disk-based caching using diskcache:

| Content Type | TTL | Description |
|--------------|-----|-------------|
| Conference listings | 24 hours | Category page results |
| CFP details | 12 hours | Individual conference pages |
| Website content | 12 hours | Conference website HTML |
| Formatting info | 24 hours | Author guidelines |

- SHA256 hashing for URL cache keys
- Default location: `~/.cache/wikicfp-scanner/`

### Output Formatters (`output/formatters.py`)

Multiple output formats:

- **Table**: Rich terminal UI with colors, panels
- **JSON**: Complete structured data export
- **CSV**: Spreadsheet-compatible format

## Data Models (`models.py`)

Pydantic-based data models:

### Paper

```python
class Paper:
    title: str
    abstract: str
    keywords: list[str]
    full_text: str | None
    source_path: Path | None
```

### Conference

```python
class Conference:
    event_id: str
    name: str
    acronym: str
    deadline: date | None
    website_url: str | None
    submission_url: str | None
    cfp_text: str | None
    topics: list[str]
    formatting: SubmissionFormat | None
```

### RelevanceScore

```python
class RelevanceScore:
    topic_match: float  # 0.0 to 1.0
    reasoning: str
    matched_topics: list[str]
    confidence: float
```

### RankedConference

```python
class RankedConference:
    conference: Conference
    relevance: RelevanceScore
    core_rank: CoreRank
    deadline_score: float
    combined_score: float
```

## Data Flow

```
┌──────────────────────────────────────────────────────────────┐
│ 1. INPUT: User provides PDF or title+abstract               │
└──────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌──────────────────────────────────────────────────────────────┐
│ 2. EXTRACT: PDFExtractor extracts paper content              │
│    - Title, abstract, keywords from PDF                      │
│    - Or direct text input                                    │
└──────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌──────────────────────────────────────────────────────────────┐
│ 3. SCRAPE: WikiCFPScraper fetches conference listings        │
│    - Async scraping with rate limiting                       │
│    - Caching for performance                                 │
└──────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌──────────────────────────────────────────────────────────────┐
│ 4. DETAILS: Fetch CFP details for each conference            │
│    - Submission deadlines                                    │
│    - Topics and CFP text                                     │
└──────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌──────────────────────────────────────────────────────────────┐
│ 5. FILTER: Remove conferences outside deadline range         │
│    - Default: 7-120 days from now                            │
└──────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌──────────────────────────────────────────────────────────────┐
│ 6. ENRICH: ConferenceSiteScraper extracts submission info    │
│    - Submission URLs (EasyChair, CMT, etc.)                  │
│    - Author guidelines and formatting                        │
└──────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌──────────────────────────────────────────────────────────────┐
│ 7. ANALYZE: ClaudeAnalyzer computes relevance scores         │
│    - Paper-conference topic matching                         │
│    - Reasoning and matched topics                            │
└──────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌──────────────────────────────────────────────────────────────┐
│ 8. RANK: ConferenceScorer computes combined scores           │
│    - 50% topic match + 30% deadline + 20% CORE tier          │
│    - Sort by combined score                                  │
└──────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌──────────────────────────────────────────────────────────────┐
│ 9. OUTPUT: Format and display results                        │
│    - Rich table, JSON, or CSV                                │
└──────────────────────────────────────────────────────────────┘
```

## Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| click | >= 8.1.0 | CLI framework |
| httpx | >= 0.27.0 | Async HTTP client |
| beautifulsoup4 | >= 4.12.0 | HTML parsing |
| lxml | >= 5.0.0 | Fast HTML parser |
| pdfplumber | >= 0.11.0 | PDF extraction |
| pypdf | >= 4.0.0 | PDF fallback |
| rich | >= 13.0.0 | Terminal formatting |
| pydantic | >= 2.0.0 | Data validation |
| diskcache | >= 5.6.0 | Persistent caching |

## Design Decisions

### Async Architecture

The scraping pipeline is fully async for performance:

- httpx for async HTTP requests
- A small per-host rate limiter (`HostRateLimiter`)
- AsyncIO for concurrent operations

### Caching Strategy

Disk-based caching minimizes repeated requests:

- Different TTLs based on content volatility
- SHA256 URL hashing for cache keys
- Graceful handling of cache misses

### Claude CLI Integration

Uses subprocess instead of API SDK:

- Leverages existing Claude CLI authentication
- No need for separate API key management
- Fallback to default scores if Claude unavailable

### Modular Design

Clear separation of concerns:

- Each module has single responsibility
- Easy to test and extend
- Pluggable components (e.g., different analyzers)
