# Contributing

Thank you for your interest in contributing to WikiCFP Scanner! This guide will help you get started.

## Getting Started

### Prerequisites

- Python 3.10+
- [uv](https://github.com/astral-sh/uv) package manager
- [Claude CLI](https://claude.ai/code) (for testing relevance analysis)
- Git

### Development Environment

```bash
# Clone the repository
git clone https://github.com/neul-labs/wikicfp-cli
cd wikicfp-cli

# Install with development dependencies
uv sync --all-extras

# Verify installation
uv run wikicfp --version
```

## Code Style

We use [Ruff](https://github.com/astral-sh/ruff) for linting and formatting.

### Check Code

```bash
uv run ruff check .
```

### Auto-fix Issues

```bash
uv run ruff check --fix .
```

### Format Code

```bash
uv run ruff format .
```

### Configuration

Ruff is configured in `pyproject.toml`:

```toml
[tool.ruff]
line-length = 100
target-version = "py310"

[tool.ruff.lint]
select = ["E", "F", "I", "N", "W"]
```

Rules:

- **E**: pycodestyle errors
- **F**: Pyflakes
- **I**: isort (import sorting)
- **N**: pep8-naming
- **W**: pycodestyle warnings

## Making Changes

### 1. Create a Branch

```bash
git checkout -b feature/your-feature-name
```

Use descriptive branch names:

- `feature/add-arxiv-support`
- `fix/deadline-parsing-error`
- `docs/update-installation-guide`

### 2. Make Your Changes

- Follow existing code patterns
- Add docstrings for public functions
- Update documentation if needed
- Keep commits focused and atomic

### 3. Test Your Changes

```bash
# Run tests (when available)
uv run pytest

# Manual testing
uv run wikicfp scan --pdf test-paper.pdf

# Check code style
uv run ruff check .
uv run ruff format --check .
```

### 4. Commit Your Changes

Write clear commit messages:

```
Add arXiv URL support for paper input

- Parse arXiv URLs to extract paper metadata
- Fetch abstract using arXiv API
- Add --arxiv option to scan command
```

### 5. Submit a Pull Request

1. Push your branch to GitHub
2. Open a Pull Request
3. Fill out the PR template
4. Wait for review

## Areas for Contribution

### High Priority

- [ ] Add unit tests for core modules
- [ ] Set up GitHub Actions CI/CD
- [ ] Improve error handling and messages
- [ ] Add more submission system detectors

### Feature Ideas

- [ ] arXiv URL support for paper input
- [ ] Conference deadline notifications/reminders
- [ ] Historical ranking data and trends
- [ ] Web interface (FastAPI/Streamlit)
- [ ] Conference calendar export (ICS)
- [ ] Paper recommendation based on past submissions

### Documentation

- [ ] Additional usage examples
- [ ] Video tutorials
- [ ] API documentation
- [ ] Translations (i18n)

### Testing

- [ ] Unit tests for scrapers
- [ ] Unit tests for ranking algorithm
- [ ] Integration tests
- [ ] Mock responses for WikiCFP

## Code Organization

```
src/wikicfp_scanner/
├── cli.py          # CLI commands (Click)
├── config.py       # Configuration dataclasses
├── models.py       # Pydantic data models
├── analysis/       # AI analysis (Claude)
├── cache/          # Disk caching
├── output/         # Output formatting
├── pdf/            # PDF extraction
├── ranking/        # Scoring algorithm
└── scrapers/       # Web scraping
```

### Adding a New Command

1. Add the command function in `cli.py`
2. Decorate with `@main.command()`
3. Use Click decorators for options
4. Update `cli-reference.md` documentation

### Adding a New Scraper

1. Create module in `scrapers/`
2. Inherit from `BaseScraper`
3. Implement scraping logic
4. Add rate limiting if needed

### Adding a New Output Format

1. Add method to `OutputFormatter` in `output/formatters.py`
2. Update CLI to accept new format choice
3. Document in `cli-reference.md`

## Testing Guidelines

### Unit Tests

```python
# tests/test_scorer.py
import pytest
from wikicfp_scanner.ranking.scorer import ConferenceScorer

def test_deadline_score():
    scorer = ConferenceScorer(config, core_lookup)
    # Test deadline scoring logic
    assert scorer.calculate_deadline_score(30) == 1.0
```

### Integration Tests

```python
# tests/test_integration.py
@pytest.mark.asyncio
async def test_full_scan():
    # Test complete scanning workflow
    pass
```

### Running Tests

```bash
# Run all tests
uv run pytest

# Run with coverage
uv run pytest --cov=wikicfp_scanner

# Run specific test file
uv run pytest tests/test_scorer.py
```

## Documentation

Documentation uses MkDocs with Material theme.

### Preview Locally

```bash
cd documentation
pip install -r requirements-docs.txt
mkdocs serve
```

Open http://localhost:8000 to preview.

### Build Documentation

```bash
mkdocs build
```

### Documentation Style

- Use clear, concise language
- Include code examples
- Add admonitions for tips/warnings
- Keep examples up to date with code

## Pull Request Guidelines

### Before Submitting

- [ ] Code passes `ruff check .`
- [ ] Code is formatted with `ruff format .`
- [ ] Tests pass (if applicable)
- [ ] Documentation is updated
- [ ] Commit messages are clear

### PR Template

```markdown
## Summary
Brief description of changes

## Changes
- List of specific changes

## Testing
How the changes were tested

## Documentation
- [ ] Docs updated
- [ ] Examples added
```

## Questions?

- **Bug Reports**: Open a GitHub issue
- **Feature Requests**: Open a GitHub issue with `[Feature]` prefix
- **Questions**: Open a GitHub discussion

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
