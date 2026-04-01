# WikiCFP Scanner

[![PyPI version](https://img.shields.io/pypi/v/wikicfp-scanner)](https://pypi.org/project/wikicfp-scanner/)
[![Python](https://img.shields.io/pypi/pyversions/wikicfp-scanner)](https://pypi.org/project/wikicfp-scanner/)
[![License](https://img.shields.io/pypi/l/wikicfp-scanner)](https://github.com/dipankar/wikicfp-cli/blob/main/LICENSE)
[![Code style: Ruff](https://img.shields.io/badge/code%20style-ruff-000000)](https://github.com/astral-sh/ruff)

**Stop manually searching for conferences. Let AI find the perfect venue for your paper.**

WikiCFP Scanner is a command-line tool that scrapes [WikiCFP](http://www.wikicfp.com) for upcoming conferences, extracts information from your research paper (PDF or text), and uses Claude AI to rank conferences by relevance to your work.

## Key Features

- **Paper Analysis** - Extract title, abstract, and keywords from PDF papers
- **Smart Scraping** - Async scraping of WikiCFP with rate limiting and caching
- **AI-Powered Matching** - Claude AI analyzes paper-conference relevance
- **CORE Rankings** - Integrates CORE conference rankings (A*, A, B, C)
- **Submission Details** - Extracts submission URLs and formatting requirements
- **Multiple Outputs** - Table (Rich), JSON, and CSV output formats
- **Persistent Cache** - Disk-based caching to minimize repeated requests

## Quick Start

### Prerequisites

- Python 3.10+
- [uv](https://github.com/astral-sh/uv) package manager (recommended)
- [Claude CLI](https://claude.ai/code) installed and configured

### Installation

```bash
# Using pip (recommended)
pip install wikicfp-scanner

# Using uv
uv tool install wikicfp-scanner

# Or from source
pip install git+https://github.com/dipankar/wikicfp-cli
```

### Basic Usage

```bash
# Scan using a PDF
wikicfp scan --pdf my-paper.pdf

# Scan using title and abstract
wikicfp scan --title "My Paper Title" --abstract "Paper abstract text..."

# Specify categories and output format
wikicfp scan --pdf paper.pdf -c "machine learning" -c "deep learning" --output json

# Adjust deadline range
wikicfp scan --pdf paper.pdf --min-deadline-days 14 --max-deadline-days 90
```

## CLI Commands

| Command | Description |
|---------|-------------|
| `wikicfp scan` | Scan WikiCFP for matching conferences |
| `wikicfp list-categories` | List available CS categories |
| `wikicfp download-core` | Download CORE rankings CSV |
| `wikicfp clear-cache` | Clear the cache directory |

## Documentation

Full documentation available at: https://dipankar.github.io/wikicfp-cli/

- [Installation Guide](https://dipankar.github.io/wikicfp-cli/installation/)
- [Quick Start Tutorial](https://dipankar.github.io/wikicfp-cli/quickstart/)
- [CLI Reference](https://dipankar.github.io/wikicfp-cli/cli-reference/)
- [Configuration](https://dipankar.github.io/wikicfp-cli/configuration/)

## Contributing

Contributions are welcome! Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

### Development Setup

```bash
git clone https://github.com/dipankar/wikicfp-cli
cd wikicfp-cli
uv sync --all-extras
uv run ruff check .
uv run pytest
```

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Acknowledgments

- [WikiCFP](http://www.wikicfp.com) for conference data
- [CORE Rankings](https://portal.core.edu.au/conf-ranks/) for ranking data
- [Claude AI](https://claude.ai) for relevance analysis
