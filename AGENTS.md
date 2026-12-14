# AGENTS.md

Guidance for coding agents (and humans) working on wikicfp-cli. It's an unofficial Python CLI (`wikicfp`, package `wikicfp-scanner`) that finds upcoming WikiCFP conferences for a research paper and ranks them with Claude and CORE tiers.

## Commands

These match `.github/workflows/ci.yml` and the `Makefile`. Use `uv`:

```sh
uv sync --all-extras                 # make install
uv run ruff check .                  # make lint
uv run ruff format --check .         # CI format check (make format rewrites files)
uv run mypy src/wikicfp_scanner      # make typecheck
uv run pytest                        # make test (coverage must stay >= 45%)
uv build && uv run twine check dist/*
```

CI runs the tests on Python 3.10, 3.11 and 3.12. Code must stay compatible with 3.10 (`requires-python = ">=3.10"`, ruff `target-version = "py310"`, line length 100). mypy uses `disallow_untyped_defs`, so every function needs type annotations.

## Layout

- `src/wikicfp_scanner/cli.py`: click entry point and the output/error contract.
- `src/wikicfp_scanner/pipeline.py`: the scan pipeline, shared by the CLI and MCP server. It runs listings, then detail pages, conference sites, relevance, then ranking.
- `src/wikicfp_scanner/scrapers/`:
  - `base.py`: HTTP, retries, a per-host rate limiter of 5 s by default, and the cache.
  - `wikicfp.py`: WikiCFP listings and event pages.
  - `conference_site.py`: submission links and author guidelines.
- `src/wikicfp_scanner/analysis/claude_analyzer.py`: relevance and formatting analysis via the Claude Code CLI (`claude -p`).
- `src/wikicfp_scanner/ranking/`: CORE CSV lookup and scoring.
- `src/wikicfp_scanner/mcp_server.py`: the optional MCP server (`[mcp]` extra).
- `src/wikicfp_scanner/errors.py`: error codes and exit codes.
- `src/wikicfp_scanner/config.py`: defaults, categories and paths.
- `tests/`: unit tests. `tests/fixtures/` holds saved WikiCFP pages and a CORE CSV.
- `documentation/docs/`: user docs (MkDocs). `cli-reference.md` documents flags and exit codes.

## Conventions

- This CLI follows the shared agent-CLI contract:
  - Results go to stdout. Progress, logs and warnings go to stderr.
  - In JSON mode errors are one object on stderr: `{"error": {"code", "message", "hint"}}`.
  - Exit codes are `0` ok, `1` general/upstream, `2` usage, `3` config, `4` not found, `5` rate limited, `6` network (`errors.py`).
  - Retries use backoff.
- `scan` prints a table on a terminal and JSON when piped (`-o` or `WIKICFP_OUTPUT` override this). Cross-CLI convergence is discussed at https://github.com/dipankar/.github/discussions/3.
- Tests never touch the network. Mock HTTP with `respx`, and use the saved pages in `tests/fixtures/`. In tests, set `rate_limit_seconds` to 0 (or near 0).
- Tests must not need the `claude` binary or an API key. The analyzer has to degrade gracefully when Claude is unavailable.
- Respect WikiCFP's crawl limit (one page every 5 seconds). Don't lower the default `rate_limit_seconds`.
- Update `documentation/docs/cli-reference.md` when you change flags, output or exit codes.

## What not to touch

- `README.md`: owned by the maintainer.
- The version in `pyproject.toml`, `CHANGELOG.md` release headings, tags and the release workflow: owned by the maintainer.
- Don't commit cache directories, `dist/` or real paper PDFs.

## Picking work

- Open issues labelled `agent-ready` name the files involved and say what "done" means: https://github.com/dipankar/wikicfp-cli/issues?q=is%3Aopen+label%3Aagent-ready
- Roadmap board: https://github.com/users/dipankar/projects/4
- This repository's [CONTRIBUTING.md](CONTRIBUTING.md). The general guide for all of the maintainer's projects is at https://github.com/dipankar/.github/blob/main/CONTRIBUTING.md.

Comment on an issue to claim it before starting, and reference it in the pull request.
