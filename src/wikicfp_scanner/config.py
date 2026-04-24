"""Configuration for WikiCFP Scanner."""

import logging
import os
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class ScraperConfig:
    """Configuration for web scraping."""

    rate_limit_seconds: float = 5.0  # WikiCFP requires 1 page per 5 seconds
    max_retries: int = 3
    retry_backoff: float = 2.0
    timeout_seconds: float = 30.0
    user_agent: str = "WikiCFP-Scanner/1.0 (Academic Research Tool)"


@dataclass
class CacheConfig:
    """Configuration for caching."""

    cache_dir: Path = field(default_factory=lambda: Path.home() / ".cache" / "wikicfp-scanner")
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
    core_rankings_path: Path = field(
        default_factory=lambda: Path(__file__).parent.parent.parent / "data" / "core_rankings.csv"
    )
    claude_path: str = field(default_factory=lambda: os.environ.get("CLAUDE_PATH", "claude"))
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
