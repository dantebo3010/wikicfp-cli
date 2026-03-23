# CLI Reference

Complete reference for all WikiCFP Scanner commands.

## Global Options

```bash
wikicfp [OPTIONS] COMMAND [ARGS]...
```

| Option | Description |
|--------|-------------|
| `--version` | Show version and exit |
| `--help` | Show help message and exit |

---

## scan

Scan WikiCFP for conferences matching your paper.

```bash
wikicfp scan [OPTIONS]
```

### Input Options

You must provide either a PDF or both title and abstract.

| Option | Type | Description |
|--------|------|-------------|
| `--pdf`, `-p` | PATH | Path to paper PDF file |
| `--title`, `-t` | TEXT | Paper title (required if no PDF) |
| `--abstract`, `-a` | TEXT | Paper abstract (required if no PDF) |

### Search Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `--categories`, `-c` | TEXT | All CS categories | Categories to search. Can be repeated for multiple categories |
| `--limit`, `-l` | INT | 20 | Maximum conferences to display in results |
| `--max-conferences` | INT | 50 | Maximum conferences to analyze in detail |

### Deadline Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `--min-deadline-days` | INT | 7 | Minimum days until deadline (filter out too-soon deadlines) |
| `--max-deadline-days` | INT | 120 | Maximum days until deadline (filter out too-far deadlines) |

### Output Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `--output`, `-o` | CHOICE | table | Output format: `table`, `json`, or `csv` |

### Cache Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `--cache-dir` | PATH | ~/.cache/wikicfp-scanner | Custom cache directory |
| `--no-cache` | FLAG | False | Disable caching (slower, fresh data) |

### Examples

```bash
# Basic scan with PDF
wikicfp scan --pdf paper.pdf

# Scan with title and abstract
wikicfp scan \
  --title "Neural Network Pruning Techniques" \
  --abstract "This paper surveys modern approaches to..."

# Search specific categories
wikicfp scan --pdf paper.pdf \
  -c "artificial intelligence" \
  -c "machine learning" \
  -c "deep learning"

# Custom deadline range
wikicfp scan --pdf paper.pdf \
  --min-deadline-days 14 \
  --max-deadline-days 60

# Export as JSON
wikicfp scan --pdf paper.pdf --output json > results.json

# Export as CSV
wikicfp scan --pdf paper.pdf --output csv > results.csv

# Disable caching for fresh results
wikicfp scan --pdf paper.pdf --no-cache

# Limit detailed analysis to 25 conferences
wikicfp scan --pdf paper.pdf --max-conferences 25 --limit 10
```

---

## list-categories

Display all available CS categories for searching.

```bash
wikicfp list-categories
```

### Output

```
Available CS Categories:

  - artificial intelligence
  - machine learning
  - deep learning
  - computer vision
  - natural language processing
  - data mining
  - databases
  - software engineering
  - programming languages
  - computer networks
  - distributed systems
  - computer security
  - cryptography
  - human computer interaction
  - computer graphics
  - algorithms
  - theory of computation
  - operating systems
  - robotics
  - information retrieval
```

---

## download-core

Download CORE conference rankings CSV for local lookup.

```bash
wikicfp download-core --output PATH
```

### Options

| Option | Type | Required | Description |
|--------|------|----------|-------------|
| `--output`, `-o` | PATH | Yes | Output CSV file path |

### Example

```bash
wikicfp download-core -o data/core_rankings.csv
```

### Notes

- Automatic download may fail due to CORE portal restrictions
- If failed, manually download from [portal.core.edu.au/conf-ranks/](https://portal.core.edu.au/conf-ranks/)
- Click "Export" on the CORE portal and save the CSV file

---

## clear-cache

Clear all cached data from the cache directory.

```bash
wikicfp clear-cache
```

### What Gets Cleared

- Conference listings (24-hour TTL)
- CFP details (12-hour TTL)
- Website content (12-hour TTL)
- Formatting information (24-hour TTL)

### When to Use

- After WikiCFP updates their data
- When experiencing stale results
- To free up disk space

---

## Output Formats

### Table (default)

Rich, colorized terminal table with:

- Ranked list of conferences
- Color-coded CORE rankings
- Match percentages
- Combined scores
- Detailed panels for top 3 results

### JSON

Complete structured data export:

```json
[
  {
    "rank": 1,
    "conference": {
      "name": "ACL 2024",
      "acronym": "ACL",
      "deadline": "2024-04-15",
      "website_url": "https://acl2024.org",
      "submission_url": "https://openreview.net/...",
      "topics": ["NLP", "computational linguistics"]
    },
    "relevance": {
      "topic_match": 0.95,
      "reasoning": "Strong alignment with...",
      "matched_topics": ["language models", "transformers"]
    },
    "core_rank": "A*",
    "combined_score": 0.92
  }
]
```

### CSV

Spreadsheet-compatible format with columns:

```
rank,name,acronym,deadline,core_rank,topic_match,combined_score,submission_url
1,ACL 2024,ACL,2024-04-15,A*,0.95,0.92,https://openreview.net/...
```

---

## Exit Codes

| Code | Description |
|------|-------------|
| 0 | Success |
| 1 | Error (invalid input, scan failure, etc.) |
| 2 | Usage error (missing required options) |
