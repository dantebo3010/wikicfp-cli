"""Configuration for WikiCFP Scanner."""

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path

from . import __version__

PROJECT_URL = "https://github.com/dipankar/wikicfp-cli"

# Claude Code model aliases ("sonnet", "haiku", "opus") always resolve to the
# current model of that family; a full model id such as "claude-haiku-5-5"
# also works.
DEFAULT_RELEVANCE_MODEL = "sonnet"
DEFAULT_FORMATTING_MODEL = "haiku"


def _default_user_agent() -> str:
    return f"wikicfp-scanner/{__version__} (+{PROJECT_URL})"


def _xdg_dir(env_var: str, fallback: Path) -> Path:
    value = os.environ.get(env_var)
    return Path(value) if value else fallback


def default_cache_dir() -> Path:
    """Cache directory: $WIKICFP_CACHE_DIR, else $XDG_CACHE_HOME/wikicfp-scanner."""
    override = os.environ.get("WIKICFP_CACHE_DIR")
    if override:
        return Path(override).expanduser()
    return _xdg_dir("XDG_CACHE_HOME", Path.home() / ".cache") / "wikicfp-scanner"


def default_core_rankings_path() -> Path:
    """Locate the CORE rankings CSV.

    Order: $WIKICFP_CORE_RANKINGS, ./data/core_rankings.csv (the path the docs
    used to suggest) if it exists, else $XDG_DATA_HOME/wikicfp-scanner/core_rankings.csv,
    which is where ``wikicfp download-core`` saves by default.
    """
    override = os.environ.get("WIKICFP_CORE_RANKINGS")
    if override:
        return Path(override).expanduser()
    legacy = Path("data") / "core_rankings.csv"
    if legacy.exists():
        return legacy
    data_home = _xdg_dir("XDG_DATA_HOME", Path.home() / ".local" / "share")
    return data_home / "wikicfp-scanner" / "core_rankings.csv"


@dataclass
class ScraperConfig:
    """Configuration for web scraping."""

    # Minimum gap between two requests to the same host. WikiCFP asks crawlers
    # for no more than one page every 5 seconds.
    rate_limit_seconds: float = 5.0
    max_retries: int = 3  # total attempts per URL
    retry_backoff: float = 1.0  # first retry delay in seconds; doubles each attempt
    max_retry_wait_seconds: float = 60.0  # cap for backoff and Retry-After
    timeout_seconds: float = 30.0
    connect_timeout_seconds: float = 10.0
    user_agent: str = field(default_factory=_default_user_agent)


@dataclass
class CacheConfig:
    """Configuration for caching."""

    cache_dir: Path = field(default_factory=default_cache_dir)
    conference_ttl_hours: int = 24
    cfp_ttl_hours: int = 12
    website_ttl_hours: int = 12
    formatting_ttl_hours: int = 24


@dataclass
class RankingConfig:
    """Configuration for conference ranking."""

    # Weights for combined score (must sum to 1.0)
    topic_weight: float = 0.5
    deadline_weight: float = 0.3
    tier_weight: float = 0.2

    # Deadline scoring parameters
    ideal_deadline_days: int = 30  # Optimal days until deadline
    min_deadline_days: int = 7  # Below this, deadline is too soon
    max_deadline_days: int = 120  # Beyond this, deadline is too far


@dataclass
class Config:
    """Main configuration."""

    scraper: ScraperConfig = field(default_factory=ScraperConfig)
    cache: CacheConfig = field(default_factory=CacheConfig)
    ranking: RankingConfig = field(default_factory=RankingConfig)
    core_rankings_path: Path = field(default_factory=default_core_rankings_path)
    claude_path: str = field(default_factory=lambda: os.environ.get("CLAUDE_PATH", "claude"))
    claude_model: str = field(
        default_factory=lambda: os.environ.get("WIKICFP_CLAUDE_MODEL", DEFAULT_RELEVANCE_MODEL)
    )
    claude_formatting_model: str = field(
        default_factory=lambda: os.environ.get(
            "WIKICFP_CLAUDE_FORMATTING_MODEL", DEFAULT_FORMATTING_MODEL
        )
    )
    claude_timeout_seconds: float = 90.0
    use_claude: bool = True
    log_level: int = field(default=logging.WARNING)


# CS categories to scrape from WikiCFP
CS_CATEGORIES = [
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

# Known submission systems for link detection
SUBMISSION_SYSTEMS = {
    "easychair": "easychair.org",
    "cmt": "cmt3.research.microsoft.com",
    "openreview": "openreview.net",
    "hotcrp": "hotcrp.com",
    "softconf": "softconf.com",
    "edas": "edas.info",
}

# Common template patterns for formatting detection
TEMPLATE_PATTERNS = {
    "IEEE": ["ieee", "ieeetran", "ieee conference format"],
    "ACM": ["acm", "acmart", "sigconf", "acm format"],
    "Springer LNCS": ["lncs", "lecture notes in computer science", "springer"],
    "AAAI": ["aaai", "aaai format", "aaai style"],
    "NeurIPS": ["neurips", "nips style"],
    "ICML": ["icml", "icml format"],
    "CVPR": ["cvpr", "cvpr style"],
    "ICLR": ["iclr", "iclr format"],
    "EMNLP": ["emnlp", "acl anthology"],
    "ACL": ["acl", "acl format"],
}
