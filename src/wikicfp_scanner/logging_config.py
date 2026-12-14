"""Logging configuration for WikiCFP Scanner."""

import logging
import sys


class RichLogHandler(logging.StreamHandler):
    """Custom handler that avoids Rich console conflicts."""

    def __init__(self) -> None:
        super().__init__(stream=sys.stderr)


def setup_logging(verbose: int = 0, quiet: bool = False) -> None:
    """Configure logging for the application.

    Args:
        verbose: Verbosity level (0 = WARNING, 1 = INFO, 2+ = DEBUG).
        quiet: If True, suppress all logs except CRITICAL.
    """
    if quiet:
        level = logging.CRITICAL
    elif verbose >= 2:
        level = logging.DEBUG
    elif verbose == 1:
        level = logging.INFO
    else:
        level = logging.WARNING

    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[RichLogHandler()],
        force=True,
    )
    # PDF libraries log a warning for every malformed object; keep them quiet
    # unless debugging.
    if level > logging.DEBUG:
        for noisy in ("pypdf", "pdfminer", "pdfplumber"):
            logging.getLogger(noisy).setLevel(logging.ERROR)
