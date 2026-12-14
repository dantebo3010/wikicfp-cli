"""CLI entry point for WikiCFP Scanner.

Output contract: results go to stdout and nothing else does; progress, logs and
warnings go to stderr. ``scan`` defaults to a table on a terminal and JSON when
stdout is piped. In JSON mode errors are one JSON object on stderr:
``{"error": {"code": ..., "message": ..., "hint": ...}}``. Exit codes are in
``errors.py`` and documented in documentation/docs/cli-reference.md.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import click
import httpx
from rich.console import Console
from rich.progress import BarColumn, MofNCompleteColumn, Progress, SpinnerColumn, TextColumn

from . import __version__
from .cache.file_cache import FileCache
from .config import CS_CATEGORIES, Config, default_core_rankings_path
from .errors import (
    EXIT_ERROR,
    EXIT_NETWORK,
    EXIT_USAGE,
    ScannerError,
)
from .logging_config import setup_logging
from .output.formatters import OutputFormatter
from .pipeline import load_paper, run_scan

logger = logging.getLogger(__name__)

# Human-facing messages and progress: stderr. Tables: stdout.
console = Console(stderr=True)
stdout_console = Console()

OUTPUT_FORMATS = ("table", "json", "csv")
_STAGE_LABELS = {
    "listing": "Scraping WikiCFP listings",
    "details": "Fetching CFP details",
    "sites": "Checking conference sites",
    "relevance": "Analyzing relevance with Claude",
}


def _argv_output_format(argv: Sequence[str]) -> str | None:
    for i, arg in enumerate(argv):
        if arg in ("-o", "--output") and i + 1 < len(argv):
            return argv[i + 1]
        if arg.startswith("--output="):
            return arg.split("=", 1)[1]
    return None


def resolve_output_format(explicit: str | None) -> str:
    """--output, else $WIKICFP_OUTPUT, else table on a terminal and json when piped."""
    if explicit:
        return explicit
    env = os.environ.get("WIKICFP_OUTPUT", "").lower()
    if env in OUTPUT_FORMATS:
        return env
    return "table" if sys.stdout.isatty() else "json"


def _json_errors(argv: Sequence[str]) -> bool:
    return resolve_output_format(_argv_output_format(argv)) == "json"


def emit_error(err: ScannerError, as_json: bool) -> None:
    if as_json:
        click.echo(json.dumps(err.to_dict()), err=True)
    else:
        click.echo(f"Error: {err.message}", err=True)
        if err.hint:
            click.echo(f"Hint: {err.hint}", err=True)


class ScannerGroup(click.Group):
    """Click group that applies the error and exit-code contract."""

    def main(
        self,
        args: Sequence[str] | None = None,
        prog_name: str | None = None,
        complete_var: str | None = None,
        standalone_mode: bool = True,
        **extra: Any,
    ) -> Any:
        argv = list(sys.argv[1:] if args is None else args)
        if not standalone_mode:
            return super().main(argv, prog_name, complete_var, standalone_mode, **extra)
        try:
            rv = super().main(argv, prog_name, complete_var, standalone_mode=False, **extra)
        except ScannerError as e:
            emit_error(e, _json_errors(argv))
            sys.exit(e.exit_code)
        except click.UsageError as e:
            if _json_errors(argv):
                emit_error(ScannerError("usage_error", e.format_message(), exit_code=2), True)
            else:
                e.show()
            sys.exit(EXIT_USAGE)
        except click.ClickException as e:
            if _json_errors(argv):
                emit_error(ScannerError("error", e.format_message(), exit_code=e.exit_code), True)
            else:
                e.show()
            sys.exit(e.exit_code)
        except click.Abort:
            click.echo("Aborted!", err=True)
            sys.exit(130)
        except KeyboardInterrupt:
            sys.exit(130)
        except Exception as e:  # last resort: keep the error contract
            logger.debug("Unhandled error", exc_info=True)
            emit_error(
                ScannerError(
                    "internal_error",
                    f"{type(e).__name__}: {e}",
                    "Re-run with -vv for a traceback and report it at "
                    "https://github.com/dipankar/wikicfp-cli/issues",
                ),
                _json_errors(argv),
            )
            sys.exit(EXIT_ERROR)
        # standalone_mode=False returns the exit code for --help/--version.
        sys.exit(rv if isinstance(rv, int) else 0)


@click.group(cls=ScannerGroup)
@click.version_option(version=__version__)
@click.option(
    "--verbose", "-v", count=True, default=0, help="Increase verbosity (use -vv for debug)"
)
@click.option("--quiet", "-q", is_flag=True, help="Suppress progress and non-critical output")
@click.pass_context
def main(ctx: click.Context, verbose: int, quiet: bool) -> None:
    """WikiCFP Conference Scanner - Find relevant conferences for your paper.

    Unofficial. Not affiliated with or endorsed by WikiCFP or CORE.
    """
    setup_logging(verbose=verbose, quiet=quiet)
    ctx.ensure_object(dict)
    ctx.obj["verbose"] = verbose
    ctx.obj["quiet"] = quiet


def _info(ctx: click.Context, message: str) -> None:
    if not (ctx.obj or {}).get("quiet"):
        console.print(message)


@main.command()
@click.option("--pdf", "-p", type=click.Path(dir_okay=False), help="Path to paper PDF")
@click.option("--title", "-t", type=str, help="Paper title (overrides the PDF's)")
@click.option("--abstract", "-a", type=str, help="Paper abstract (overrides the PDF's)")
@click.option(
    "--categories", "-c", multiple=True, help="Specific categories to search (can repeat)"
)
@click.option(
    "--limit", "-l", default=20, type=click.IntRange(min=1), help="Maximum conferences to output"
)
@click.option(
    "--output",
    "-o",
    type=click.Choice(OUTPUT_FORMATS),
    default=None,
    help="Output format [default: table on a terminal, json when piped; env WIKICFP_OUTPUT]",
)
@click.option("--cache-dir", type=click.Path(file_okay=False), help="Cache directory path")
@click.option("--no-cache", is_flag=True, help="Disable caching")
@click.option(
    "--min-deadline-days", default=7, type=click.IntRange(min=0), help="Minimum days until deadline"
)
@click.option(
    "--max-deadline-days",
    default=120,
    type=click.IntRange(min=0),
    help="Maximum days until deadline",
)
@click.option(
    "--max-conferences",
    default=50,
    type=click.IntRange(min=1),
    help="Maximum conferences to analyze in detail",
)
@click.option(
    "--max-pages",
    default=1,
    type=click.IntRange(min=1),
    help="Listing pages to read per category (20 events each)",
)
@click.option(
    "--model",
    default=None,
    help="Claude model for relevance (alias or id) [default: sonnet; env WIKICFP_CLAUDE_MODEL]",
)
@click.option("--no-ai", is_flag=True, help="Skip Claude; rank by deadline and CORE tier only")
@click.option(
    "--core-rankings",
    type=click.Path(dir_okay=False),
    help="CORE rankings CSV [env WIKICFP_CORE_RANKINGS]",
)
@click.pass_context
def scan(
    ctx: click.Context,
    pdf: str | None,
    title: str | None,
    abstract: str | None,
    categories: tuple[str, ...],
    limit: int,
    output: str | None,
    cache_dir: str | None,
    no_cache: bool,
    min_deadline_days: int,
    max_deadline_days: int,
    max_conferences: int,
    max_pages: int,
    model: str | None,
    no_ai: bool,
    core_rankings: str | None,
) -> None:
    """Scan WikiCFP for conferences matching your paper."""
    output_format = resolve_output_format(output)
    if min_deadline_days > max_deadline_days:
        raise click.UsageError("--min-deadline-days must not exceed --max-deadline-days")

    config = Config()
    config.ranking.min_deadline_days = min_deadline_days
    config.ranking.max_deadline_days = max_deadline_days
    if cache_dir:
        config.cache.cache_dir = Path(cache_dir)
    if model:
        config.claude_model = model
    if no_ai:
        config.use_claude = False
    if core_rankings:
        config.core_rankings_path = Path(core_rankings)

    paper = load_paper(pdf, title, abstract)
    _info(ctx, f"[green]Title:[/] {paper.title}")
    logger.info("Starting scan with categories: %s", categories or "default")

    quiet = (ctx.obj or {}).get("quiet", False)
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        MofNCompleteColumn(),
        console=console,
        disable=quiet or not console.is_terminal,
        transient=True,
    ) as bar:
        tasks: dict[str, Any] = {}

        def progress(stage: str, done: int, total: int | None) -> None:
            if stage not in tasks:
                tasks[stage] = bar.add_task(_STAGE_LABELS.get(stage, stage), total=total)
            bar.update(tasks[stage], completed=done, total=total)

        result = asyncio.run(
            run_scan(
                config,
                paper,
                categories=list(categories) or None,
                use_cache=not no_cache,
                max_conferences=max_conferences,
                max_pages=max_pages,
                progress=progress,
            )
        )

    for warning in result.warnings:
        if not quiet:
            console.print(f"[yellow]Warning:[/] {warning}")
    _info(
        ctx,
        f"Found {result.found} conferences; {result.in_range} with deadlines in "
        f"{min_deadline_days}-{max_deadline_days} days.",
    )

    ranked = result.ranked[:limit]
    formatter = OutputFormatter(console=stdout_console)
    if output_format == "json":
        click.echo(formatter.format_json(ranked))
    elif output_format == "csv":
        click.echo(formatter.format_csv(ranked), nl=False)
    elif ranked:
        formatter.format_table(result.ranked, limit)
    else:
        console.print(
            "[yellow]No conferences with deadlines in range. Try other categories, "
            "--max-pages, or --min-deadline-days/--max-deadline-days.[/]"
        )


@main.command()
@click.option(
    "--output",
    "-o",
    type=click.Path(dir_okay=False),
    default=None,
    help="Output CSV path [default: the path 'scan' reads, see WIKICFP_CORE_RANKINGS]",
)
@click.pass_context
def download_core(ctx: click.Context, output: str | None) -> None:
    """Download CORE rankings CSV for local lookup."""
    expected_domain = "portal.core.edu.au"
    url = f"https://{expected_domain}/conf-ranks/?search=&by=all&sort=arank&page=1&do=Export"
    out_path = Path(output) if output else default_core_rankings_path()
    manual_hint = (
        "Download it manually from https://portal.core.edu.au/conf-ranks/ (Export) "
        f"and save it to {out_path}"
    )

    _info(ctx, "[cyan]Downloading CORE rankings...")
    try:
        response = httpx.get(
            url,
            follow_redirects=True,
            timeout=60,
            headers={"User-Agent": Config().scraper.user_agent},
        )
        response.raise_for_status()
    except httpx.TransportError as e:
        raise ScannerError(
            "network_error", f"Could not reach CORE portal: {e}", manual_hint, EXIT_NETWORK
        ) from e
    except httpx.HTTPStatusError as e:
        raise ScannerError(
            "upstream_error",
            f"CORE portal returned HTTP {e.response.status_code}",
            manual_hint,
            EXIT_ERROR,
        ) from e

    resolved_url = str(response.url)
    if httpx.URL(resolved_url).host != expected_domain:
        raise ScannerError(
            "upstream_error", f"Unexpected redirect to {resolved_url}", manual_hint, EXIT_ERROR
        )
    content_type = response.headers.get("content-type", "")
    if "html" in content_type or response.text.lstrip().startswith("<"):
        raise ScannerError(
            "upstream_error", "CORE portal returned a web page, not CSV", manual_hint, EXIT_ERROR
        )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(response.text, encoding="utf-8")
    _info(ctx, f"[green]Saved to {out_path}[/]")
    click.echo(str(out_path))


@main.command()
@click.option("--output", "-o", type=click.Choice(["text", "json"]), default=None)
def list_categories(output: str | None) -> None:
    """List available CS categories."""
    if (output or ("text" if sys.stdout.isatty() else "json")) == "json":
        click.echo(json.dumps(CS_CATEGORIES))
        return
    for cat in CS_CATEGORIES:
        click.echo(cat)


@main.command()
@click.option("--cache-dir", type=click.Path(file_okay=False), help="Cache directory path")
@click.pass_context
def clear_cache(ctx: click.Context, cache_dir: str | None) -> None:
    """Clear the cache directory."""
    config = Config()
    if cache_dir:
        config.cache.cache_dir = Path(cache_dir)
    cache = FileCache(config.cache)
    cache.clear()
    cache.close()
    console.print(f"[green]Cache cleared.[/] ({config.cache.cache_dir})")


@main.command()
@click.argument("shell", type=click.Choice(["bash", "zsh", "fish"]))
def completions(shell: str) -> None:
    """Print a shell completion script, e.g. `wikicfp completions bash >> ~/.bashrc`."""
    from click.shell_completion import get_completion_class

    cls = get_completion_class(shell)
    if cls is None:  # pragma: no cover - choices above are all supported
        raise click.UsageError(f"Unsupported shell: {shell}")
    click.echo(cls(main, {}, "wikicfp", "_WIKICFP_COMPLETE").source())


@main.command()
@click.option(
    "--transport",
    type=click.Choice(["stdio", "http"]),
    default="stdio",
    help="MCP transport protocol",
)
@click.option("--port", default=8080, help="HTTP port (only used with --transport http)")
@click.option("--host", default="127.0.0.1", help="HTTP host (only used with --transport http)")
def mcp(transport: str, port: int, host: str) -> None:
    """Start the Model Context Protocol (MCP) server."""
    try:
        from .mcp_server import create_mcp_server
    except ImportError as exc:
        raise ScannerError(
            "config_error",
            "MCP support is not installed",
            "Run: pip install 'wikicfp-scanner[mcp]'",
            exit_code=3,
        ) from exc

    server = create_mcp_server()

    # stdout belongs to the MCP protocol on stdio; announce on stderr.
    if transport == "stdio":
        console.print("[green]Starting MCP server on stdio...[/]")
        server.run(transport="stdio")
    else:
        console.print(f"[green]Starting MCP server on http://{host}:{port}[/]")
        server.run(transport="streamable-http", host=host, port=port)


if __name__ == "__main__":
    main()
