"""Tests for configuration."""

from pathlib import Path

import pytest

from wikicfp_scanner.config import (
    CS_CATEGORIES,
    SUBMISSION_SYSTEMS,
    TEMPLATE_PATTERNS,
    CacheConfig,
    Config,
    RankingConfig,
    ScraperConfig,
)


class TestScraperConfig:
    def test_defaults(self) -> None:
        cfg = ScraperConfig()
        assert cfg.rate_limit_seconds == 5.0
        assert cfg.max_retries == 3
        assert cfg.retry_backoff == 1.0
        assert cfg.timeout_seconds == 30.0
        assert cfg.user_agent.startswith("wikicfp-scanner/")
        assert "github.com/dipankar/wikicfp-cli" in cfg.user_agent
        assert "@" not in cfg.user_agent


class TestCacheConfig:
    def test_defaults(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("WIKICFP_CACHE_DIR", raising=False)
        monkeypatch.delenv("XDG_CACHE_HOME", raising=False)
        cfg = CacheConfig()
        assert cfg.cache_dir == Path.home() / ".cache" / "wikicfp-scanner"
        assert cfg.conference_ttl_hours == 24

    def test_env_override(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        monkeypatch.setenv("WIKICFP_CACHE_DIR", str(tmp_path / "c"))
        assert CacheConfig().cache_dir == tmp_path / "c"

    def test_custom_dir(self, tmp_path: Path) -> None:
        cfg = CacheConfig(cache_dir=tmp_path / "test")
        assert cfg.cache_dir == tmp_path / "test"


class TestRankingConfig:
    def test_weights_sum_to_one(self) -> None:
        cfg = RankingConfig()
        assert cfg.topic_weight + cfg.deadline_weight + cfg.tier_weight == pytest.approx(1.0)


class TestConfig:
    def test_claude_path_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("CLAUDE_PATH", "/custom/claude")
        cfg = Config()
        assert cfg.claude_path == "/custom/claude"

    def test_claude_path_default(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("CLAUDE_PATH", raising=False)
        cfg = Config()
        assert cfg.claude_path == "claude"

    def test_model_defaults_are_aliases(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.delenv("WIKICFP_CLAUDE_MODEL", raising=False)
        monkeypatch.delenv("WIKICFP_CLAUDE_FORMATTING_MODEL", raising=False)
        cfg = Config()
        assert cfg.claude_model == "sonnet"
        assert cfg.claude_formatting_model == "haiku"

    def test_model_env(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setenv("WIKICFP_CLAUDE_MODEL", "claude-haiku-5-5")
        assert Config().claude_model == "claude-haiku-5-5"

    def test_core_rankings_env(self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
        monkeypatch.setenv("WIKICFP_CORE_RANKINGS", str(tmp_path / "core.csv"))
        assert Config().core_rankings_path == tmp_path / "core.csv"

    def test_core_rankings_default_is_xdg_data(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        monkeypatch.delenv("WIKICFP_CORE_RANKINGS", raising=False)
        monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path))
        monkeypatch.chdir(tmp_path)  # no ./data/core_rankings.csv here
        expected = tmp_path / "wikicfp-scanner" / "core_rankings.csv"
        assert Config().core_rankings_path == expected


class TestConstants:
    def test_cs_categories_not_empty(self) -> None:
        assert len(CS_CATEGORIES) > 0
        assert "machine learning" in CS_CATEGORIES

    def test_submission_systems(self) -> None:
        assert "easychair" in SUBMISSION_SYSTEMS
        assert "openreview" in SUBMISSION_SYSTEMS

    def test_template_patterns(self) -> None:
        assert "IEEE" in TEMPLATE_PATTERNS
        assert "ACM" in TEMPLATE_PATTERNS
