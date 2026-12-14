# WikiCFP Scanner

[![PyPI version](https://img.shields.io/pypi/v/wikicfp-scanner)](https://pypi.org/project/wikicfp-scanner/)
[![Python](https://img.shields.io/pypi/pyversions/wikicfp-scanner)](https://pypi.org/project/wikicfp-scanner/)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE)

A command-line tool that finds upcoming conferences on [WikiCFP](http://www.wikicfp.com) for a research paper and ranks them by topic fit, deadline and CORE tier.

> Unofficial. Not affiliated with or endorsed by WikiCFP or CORE.

## Features

- **Paper input** - extracts title, abstract and keywords from a PDF, or takes `--title` / `--abstract` directly
- **Polite scraping** - one request per 5 seconds per host, retries with backoff on 429/5xx, and an on-disk cache with expiry
- **Relevance ranking** - asks Claude (through the [Claude Code](https://claude.com/claude-code) CLI) how well the paper fits each call for papers
- **CORE rankings** - looks up the conference tier (A*, A, B, C) from a CORE rankings CSV you download
- **Submission details** - looks for submission-system links (EasyChair, OpenReview, HotCRP, ...) and formatting rules on conference sites
- **Output** - Rich table, JSON or CSV; an optional MCP server (`wikicfp mcp`)

## Install

Requires Python 3.10+.

```bash
pip install wikicfp-scanner
# or
uv tool install wikicfp-scanner
# or from source
pip install git+https://github.com/dipankar/wikicfp-cli
```

This installs the `wikicfp` command. For relevance ranking, install and sign in to the [Claude Code](https://claude.com/claude-code) CLI (`claude`); without it, `scan` still runs and ranks by deadline and CORE tier only. For CORE tiers, run `wikicfp download-core` once.

## Quick start

```bash
# Scan using a PDF
wikicfp scan --pdf my-paper.pdf

# Scan using title and abstract
wikicfp scan --title "My Paper Title" --abstract "Paper abstract text..."

# Specific categories, JSON output
wikicfp scan --pdf paper.pdf -c "machine learning" -c "deep learning" --output json

# Deadline window; no Claude
wikicfp scan --pdf paper.pdf --min-deadline-days 14 --max-deadline-days 90 --no-ai
```

`scan` prints a table on a terminal and JSON when piped. Errors in JSON mode are a single `{"error": {"code", "message", "hint"}}` object on stderr, with exit codes 0 ok, 1 error, 2 usage, 3 config, 4 not found, 5 rate limited, 6 network; see the [CLI reference](documentation/docs/cli-reference.md#errors-and-exit-codes). The Claude model defaults to the `sonnet` alias; set `--model` or `WIKICFP_CLAUDE_MODEL` (e.g. `haiku`, `claude-haiku-5-5`).

| Command | Description |
|---------|-------------|
| `wikicfp scan` | Scan WikiCFP for matching conferences |
| `wikicfp list-categories` | List the built-in CS categories |
| `wikicfp download-core` | Download the CORE rankings CSV |
| `wikicfp clear-cache` | Clear the cache directory |
| `wikicfp completions bash\|zsh\|fish` | Print a shell completion script |
| `wikicfp mcp` | Run the MCP server (needs `pip install 'wikicfp-scanner[mcp]'`) |

## Documentation

The guides live in [`documentation/docs/`](documentation/docs/):
[installation](documentation/docs/installation.md),
[quick start](documentation/docs/quickstart.md),
[CLI reference](documentation/docs/cli-reference.md),
[configuration](documentation/docs/configuration.md),
[FAQ](documentation/docs/faq.md).

## Development

```bash
git clone https://github.com/dipankar/wikicfp-cli
cd wikicfp-cli
uv sync --all-extras
uv run ruff check . && uv run pytest
```

See [CONTRIBUTING.md](CONTRIBUTING.md).

## License

MIT. See [LICENSE](LICENSE). Conference data comes from [WikiCFP](http://www.wikicfp.com); rankings come from the [CORE portal](https://portal.core.edu.au/conf-ranks/).
