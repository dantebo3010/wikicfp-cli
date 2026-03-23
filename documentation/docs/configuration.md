# Configuration

WikiCFP Scanner uses sensible defaults but can be customized through command-line options and environment variables.

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `CLAUDE_PATH` | `claude` | Path to Claude CLI executable |

### Setting Environment Variables

Add to your shell profile (`~/.bashrc`, `~/.zshrc`, etc.):

```bash
export CLAUDE_PATH=/usr/local/bin/claude
```

## Default Settings

### Scraper Configuration

| Setting | Default | Description |
|---------|---------|-------------|
| Rate limit | 5.0 seconds | Delay between WikiCFP requests |
| Max retries | 3 | Retry attempts for failed requests |
| Retry backoff | 2.0x | Exponential backoff multiplier |
| Timeout | 30 seconds | HTTP request timeout |
| User agent | `WikiCFP-Scanner/1.0` | HTTP User-Agent header |

!!! note "Rate Limiting"
    WikiCFP requires a 5-second delay between requests to prevent overloading their servers. This is enforced automatically.

### Cache Configuration

| Setting | Default | Description |
|---------|---------|-------------|
| Cache directory | `~/.cache/wikicfp-scanner` | Location of cache files |
| Conference TTL | 24 hours | Cache lifetime for category listings |
| CFP TTL | 12 hours | Cache lifetime for CFP details |
| Website TTL | 12 hours | Cache lifetime for conference sites |
| Formatting TTL | 24 hours | Cache lifetime for format info |

Use `--cache-dir` to customize the cache location:

```bash
wikicfp scan --pdf paper.pdf --cache-dir /tmp/wikicfp-cache
```

Use `--no-cache` to disable caching entirely:

```bash
wikicfp scan --pdf paper.pdf --no-cache
```

### Ranking Configuration

The combined score is calculated using weighted factors:

| Factor | Weight | Description |
|--------|--------|-------------|
| Topic match | 50% | Claude AI's relevance analysis (0.0-1.0) |
| Deadline proximity | 30% | How close to ideal deadline |
| CORE tier | 20% | Conference ranking prestige |

#### Deadline Scoring

| Setting | Default | Description |
|---------|---------|-------------|
| Ideal deadline | 30 days | Optimal days until deadline (score = 1.0) |
| Min deadline | 7 days | Below this is too soon |
| Max deadline | 120 days | Beyond this is too far |

Deadline scoring uses a bell curve centered on the ideal (30 days). Conferences with deadlines closer to 30 days score higher.

Customize with command-line options:

```bash
wikicfp scan --pdf paper.pdf \
  --min-deadline-days 14 \
  --max-deadline-days 90
```

#### CORE Tier Scoring

| Rank | Score |
|------|-------|
| A* | 1.0 |
| A | 0.8 |
| B | 0.5 |
| C | 0.3 |
| Unranked | 0.1 |

## CORE Rankings File

For CORE tier information, the tool looks for a CSV file at:

```
data/core_rankings.csv
```

Download using:

```bash
wikicfp download-core -o data/core_rankings.csv
```

Or manually download from [CORE Portal](https://portal.core.edu.au/conf-ranks/).

## Submission Systems

The tool recognizes these submission system domains:

| System | Domain |
|--------|--------|
| EasyChair | easychair.org |
| CMT | cmt3.research.microsoft.com |
| OpenReview | openreview.net |
| HotCRP | hotcrp.com |
| SoftConf | softconf.com |
| EDAS | edas.info |

These are used to identify and extract submission URLs from conference websites.

## Template Detection

Recognized formatting templates:

| Template | Keywords |
|----------|----------|
| IEEE | ieee, ieeetran |
| ACM | acm, acmart, sigconf |
| Springer LNCS | lncs, lecture notes |
| AAAI | aaai |
| NeurIPS | neurips, nips |
| ICML | icml |
| CVPR | cvpr |
| ICLR | iclr |
| EMNLP | emnlp, acl anthology |
| ACL | acl |

These are detected in author guidelines to show formatting requirements.

## Available Categories

The 20 supported CS categories:

```python
[
    "artificial intelligence",
    "machine learning",
    "deep learning",
    "computer vision",
    "natural language processing",
    "data mining",
    "databases",
    "software engineering",
    "programming languages",
    "computer networks",
    "distributed systems",
    "computer security",
    "cryptography",
    "human computer interaction",
    "computer graphics",
    "algorithms",
    "theory of computation",
    "operating systems",
    "robotics",
    "information retrieval",
]
```

Use with `-c` flag (can repeat):

```bash
wikicfp scan --pdf paper.pdf \
  -c "machine learning" \
  -c "deep learning" \
  -c "computer vision"
```

## File Locations

| File | Location | Description |
|------|----------|-------------|
| Cache | `~/.cache/wikicfp-scanner/` | Cached HTTP responses |
| CORE rankings | `data/core_rankings.csv` | Conference rankings |

## Performance Tuning

### Speed vs. Completeness

| Option | Effect |
|--------|--------|
| `--max-conferences 25` | Analyze fewer conferences (faster) |
| `--no-cache` | Fresh data, but slower |
| `--limit 10` | Display fewer results |

### Example: Fast Scan

```bash
wikicfp scan --pdf paper.pdf \
  -c "machine learning" \
  --max-conferences 20 \
  --limit 10
```

### Example: Thorough Scan

```bash
wikicfp scan --pdf paper.pdf \
  --max-conferences 100 \
  --limit 50 \
  --no-cache
```
