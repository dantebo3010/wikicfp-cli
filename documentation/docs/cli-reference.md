# CLI Reference

Complete reference for all WikiCFP Scanner commands.

## Global Options

```bash
wikicfp [OPTIONS] COMMAND [ARGS]...
```

| Option | Description |
|--------|-------------|
| `--version` | Show version and exit |
| `--verbose`, `-v` | More logging on stderr (`-vv` for debug) |
| `--quiet`, `-q` | No progress or warnings on stderr |
| `--help` | Show help message and exit |

stdout only ever carries the command's result; progress, warnings and logs go to stderr.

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
| `--title`, `-t` | TEXT | Paper title (required if no PDF; overrides the PDF's title) |
| `--abstract`, `-a` | TEXT | Paper abstract (required if no PDF; overrides the PDF's abstract) |

### Search Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `--categories`, `-c` | TEXT | All CS categories | Categories to search. Can be repeated for multiple categories |
| `--limit`, `-l` | INT | 20 | Maximum conferences to display in results |
| `--max-conferences` | INT | 50 | Maximum conferences to analyze in detail |
| `--max-pages` | INT | 1 | Listing pages per category (20 events each, newest deadline first). Paging stops early once deadlines fall before the window |

### Analysis Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `--model` | TEXT | `sonnet` | Claude model for relevance scoring: a Claude Code alias (`sonnet`, `haiku`, `opus`) or a full id such as `claude-haiku-5-5`. Env: `WIKICFP_CLAUDE_MODEL` |
| `--no-ai` | FLAG | False | Skip Claude; rank by deadline and CORE tier only |
| `--core-rankings` | PATH | see [Configuration](configuration.md#core-rankings-file) | CORE rankings CSV. Env: `WIKICFP_CORE_RANKINGS` |

If the Claude Code CLI is missing or not signed in, the scan still completes: a warning goes to stderr and every result has `relevance.analyzed: false`. After two consecutive Claude failures the remaining calls are skipped.

### Deadline Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `--min-deadline-days` | INT | 7 | Minimum days until deadline (filter out too-soon deadlines) |
| `--max-deadline-days` | INT | 120 | Maximum days until deadline (filter out too-far deadlines) |

### Output Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `--output`, `-o` | CHOICE | auto | `table`, `json` or `csv`. Auto: table on a terminal, json when stdout is piped. Env: `WIKICFP_OUTPUT` |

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

# No Claude, cheaper model, more listing pages
wikicfp scan --pdf paper.pdf --no-ai
wikicfp scan --pdf paper.pdf --model haiku --max-pages 3
```

---

## list-categories

Display all available CS categories for searching.

```bash
wikicfp list-categories
```

One category per line on a terminal; a JSON array when piped or with `--output json`.

---

## download-core

Download CORE conference rankings CSV for local lookup.

```bash
wikicfp download-core [--output PATH]
```

### Options

| Option | Type | Default | Description |
|--------|------|---------|-------------|
| `--output`, `-o` | PATH | the path `scan` reads | Output CSV file path |

Prints the saved path on stdout. Exits non-zero (see exit codes) if the portal cannot be reached, returns an error, or returns a web page instead of CSV; in that case export the CSV manually from [portal.core.edu.au/conf-ranks/](https://portal.core.edu.au/conf-ranks/).

---

## clear-cache

Clear all cached data from the cache directory.

```bash
wikicfp clear-cache [--cache-dir PATH]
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

An array, best match first. Field names are stable; new fields may be added.

```json
[
  {
    "rank": 1,
    "event_id": 192038,
    "name": "4th International Conference on Blockchain and Applications",
    "acronym": "BLKCA 2026",
    "wikicfp_url": "http://www.wikicfp.com/cfp/servlet/event.showcfp?eventid=192038",
    "website_url": "https://blkca2026.org/index",
    "submission_url": "https://blkca2026.org/submission/index.php",
    "deadline": "2026-12-12",
    "notification": "2026-12-20",
    "conference_start": "2026-12-29",
    "conference_end": "2026-12-30",
    "location": "Virtual Conference",
    "categories": ["machine learning"],
    "core_rank": "Unranked",
    "topics": ["Blockchain and AI", "..."],
    "relevance": {
      "topic_match": 0.8,
      "reasoning": "...",
      "matched_topics": ["..."],
      "confidence": 0.9,
      "analyzed": true
    },
    "scores": {"deadline": 0.9, "tier": 0.1, "combined": 0.69},
    "formatting": {"template": "IEEE", "page_limit": 8, "...": "..."}
  }
]
```

`formatting` is present only when it was extracted. An empty result is `[]` with exit code 0.

### CSV

Columns: `Rank, Acronym, Name, Deadline, CORE, Topic Match, Combined Score, Submission URL, Website URL, Template, Page Limit, Reasoning`.

---

## completions

Print a shell completion script.

```bash
wikicfp completions bash >> ~/.bashrc
wikicfp completions zsh  >> ~/.zshrc
wikicfp completions fish > ~/.config/fish/completions/wikicfp.fish
```

---

## mcp

Run the MCP server (`pip install 'wikicfp-scanner[mcp]'`). Tools: `scan_conferences` (same pipeline and options as `scan`), `list_categories`, `get_conference_details`. Tool errors are returned as the JSON error object below.

```bash
wikicfp mcp                      # stdio
wikicfp mcp --transport http --port 8080
```

---

## Errors and Exit Codes

In JSON mode (`--output json`, or piped output with no `--output`), an error is a single JSON object on stderr:

```json
{"error": {"code": "network_error", "message": "Could not fetch any WikiCFP listing: ConnectError: ...", "hint": "Check your connection and try again later; ..."}}
```

Otherwise the message is printed as `Error: ...` / `Hint: ...` on stderr.

| Code | Meaning | Error codes |
|------|---------|-------------|
| 0 | Success (including an empty result) | |
| 1 | General or upstream error | `pdf_unreadable`, `pdf_no_text`, `upstream_error`, `internal_error` |
| 2 | Usage error | `usage_error` |
| 3 | Configuration error | `config_error` (e.g. MCP extra not installed) |
| 4 | Not found | `pdf_not_found`, `not_found` |
| 5 | Rate limited by WikiCFP (HTTP 429 after retries) | `rate_limited` |
| 6 | Network failure or timeout after retries | `network_error` |

A scan fails with 5 or 6 only when no WikiCFP listing page could be fetched; individual failed pages are logged and skipped.
