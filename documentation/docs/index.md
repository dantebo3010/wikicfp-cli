# WikiCFP Scanner

Welcome to the WikiCFP Scanner documentation.

## What is WikiCFP Scanner?

WikiCFP Scanner is a command-line tool that helps researchers find relevant academic conferences for their papers. It combines web scraping, PDF extraction, and AI analysis to rank conferences by relevance to your research.

## How It Works

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Extract   │ --> │   Scrape    │ --> │   Analyze   │
│  PDF/Text   │     │   WikiCFP   │     │  with Claude│
└─────────────┘     └─────────────┘     └─────────────┘
                           │
                           v
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   Display   │ <-- │    Rank     │ <-- │   Filter    │
│   Results   │     │ Conferences │     │ by Deadline │
└─────────────┘     └─────────────┘     └─────────────┘
```

1. **Extract** - Paper content from PDF or text input
2. **Scrape** - WikiCFP for conferences in specified categories
3. **Analyze** - Paper-conference relevance using Claude AI
4. **Filter** - Conferences by submission deadline range
5. **Rank** - Combined score (relevance + deadline + CORE tier)
6. **Display** - Results in table, JSON, or CSV format

## Quick Example

```bash
# Find conferences for your paper
wikicfp scan --pdf my-research-paper.pdf

# Filter by specific categories
wikicfp scan --pdf paper.pdf -c "machine learning" -c "deep learning"

# Export results to JSON
wikicfp scan --pdf paper.pdf --output json > results.json
```

## Supported Categories

WikiCFP Scanner supports 20 CS categories:

| Category | Category |
|----------|----------|
| Artificial Intelligence | Machine Learning |
| Deep Learning | Computer Vision |
| Natural Language Processing | Data Mining |
| Databases | Software Engineering |
| Programming Languages | Computer Networks |
| Distributed Systems | Computer Security |
| Cryptography | Human Computer Interaction |
| Computer Graphics | Algorithms |
| Theory of Computation | Operating Systems |
| Robotics | Information Retrieval |

## Quick Links

<div class="grid cards" markdown>

- :material-download: **[Installation](installation.md)**

    Get started in 5 minutes

- :material-rocket-launch: **[Quick Start](quickstart.md)**

    Your first conference scan

- :material-console: **[CLI Reference](cli-reference.md)**

    Complete command reference

- :material-cog: **[Configuration](configuration.md)**

    Customize behavior

</div>

## Requirements

- Python 3.10 or higher
- [uv](https://github.com/astral-sh/uv) package manager (recommended)
- [Claude Code CLI](https://claude.com/claude-code) (optional) for relevance analysis
