"""Shared test fixtures."""

from datetime import date
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from wikicfp_scanner.config import CacheConfig, Config, RankingConfig, ScraperConfig
from wikicfp_scanner.models import Conference, CoreRank, Paper, RelevanceScore


@pytest.fixture(autouse=True)
def _isolate_user_dirs(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Keep tests away from the real cache, CORE file and model settings."""
    monkeypatch.setenv("WIKICFP_CACHE_DIR", str(tmp_path / "user-cache"))
    monkeypatch.setenv("WIKICFP_CORE_RANKINGS", str(tmp_path / "no-core.csv"))
    for var in ("WIKICFP_CLAUDE_MODEL", "WIKICFP_CLAUDE_FORMATTING_MODEL", "WIKICFP_OUTPUT"):
        monkeypatch.delenv(var, raising=False)


@pytest.fixture
def scraper_config() -> ScraperConfig:
    return ScraperConfig(
        rate_limit_seconds=0.1,
        max_retries=1,
        timeout_seconds=5.0,
    )


@pytest.fixture
def cache_config(tmp_path: Path) -> CacheConfig:
    return CacheConfig(
        cache_dir=tmp_path / "cache",
        conference_ttl_hours=1,
        cfp_ttl_hours=1,
        website_ttl_hours=1,
        formatting_ttl_hours=1,
    )


@pytest.fixture
def ranking_config() -> RankingConfig:
    return RankingConfig(
        topic_weight=0.5,
        deadline_weight=0.3,
        tier_weight=0.2,
        ideal_deadline_days=30,
        min_deadline_days=7,
        max_deadline_days=120,
    )


@pytest.fixture
def config(
    scraper_config: ScraperConfig,
    cache_config: CacheConfig,
    ranking_config: RankingConfig,
) -> Config:
    return Config(
        scraper=scraper_config,
        cache=cache_config,
        ranking=ranking_config,
        core_rankings_path=Path(__file__).parent / "fixtures" / "core_rankings.csv",
    )


@pytest.fixture
def sample_paper() -> Paper:
    return Paper(
        title="Deep Learning for Natural Language Processing",
        abstract="We propose a novel architecture for NLP tasks...",
        keywords=["deep learning", "nlp", "transformers"],
    )


@pytest.fixture
def sample_conference() -> Conference:
    return Conference(
        event_id=12345,
        name="International Conference on Machine Learning",
        acronym="ICML",
        wikicfp_url="https://www.wikicfp.com/cfp/servlet/event.showcfp?eventid=12345",
        submission_deadline=date(2025, 6, 15),
        core_rank=CoreRank.A,
        topics=["machine learning", "deep learning"],
    )


@pytest.fixture
def sample_relevance() -> RelevanceScore:
    return RelevanceScore(
        topic_match=0.85,
        reasoning="Strong match for ML topics",
        matched_topics=["machine learning", "deep learning"],
        confidence=0.9,
    )


@pytest.fixture
def mock_core_lookup():
    lookup = MagicMock()
    lookup.lookup.return_value = CoreRank.A
    return lookup
