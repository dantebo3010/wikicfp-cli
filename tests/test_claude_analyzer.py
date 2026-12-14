"""ClaudeAnalyzer: graceful degradation, command line, response parsing (no real Claude calls)."""

import subprocess
from pathlib import Path
from unittest.mock import patch

import pytest

from wikicfp_scanner.analysis.claude_analyzer import ClaudeAnalyzer, ClaudeUnavailableError
from wikicfp_scanner.config import Config
from wikicfp_scanner.models import Conference, Paper


@pytest.fixture
def fake_claude(tmp_path: Path) -> Path:
    exe = tmp_path / "claude"
    exe.write_text("#!/bin/sh\nexit 0\n")
    exe.chmod(0o755)
    return exe


@pytest.fixture
def paper() -> Paper:
    return Paper(title="T", abstract="A" * 50)


@pytest.fixture
def conf() -> Conference:
    return Conference(event_id=1, name="Conf", acronym="C", wikicfp_url="")


def make(config_kwargs: dict | None = None, path: str = "/nonexistent/claude") -> ClaudeAnalyzer:
    cfg = Config(**(config_kwargs or {}))
    cfg.claude_path = path
    # Only the given path "exists" on PATH; ignore any real claude install.
    with patch(
        "shutil.which", side_effect=lambda p: p if p == path and Path(p).is_file() else None
    ):
        return ClaudeAnalyzer(cfg)


def completed(stdout: str = "", returncode: int = 0, stderr: str = ""):
    return subprocess.CompletedProcess(args=[], returncode=returncode, stdout=stdout, stderr=stderr)


class TestAvailability:
    def test_missing_cli_does_not_raise(self, paper, conf) -> None:
        analyzer = make()
        assert not analyzer.available
        score = analyzer.analyze_relevance(paper, conf)
        assert score.analyzed is False
        assert score.topic_match == 0.0
        assert "not found" in score.reasoning

    def test_require_raises_when_unavailable(self) -> None:
        with pytest.raises(ClaudeUnavailableError):
            make().require()

    def test_no_ai_skips_lookup(self, fake_claude) -> None:
        analyzer = make({"use_claude": False}, str(fake_claude))
        assert not analyzer.available
        assert "--no-ai" in (analyzer.unavailable_reason or "")

    def test_found_cli_is_available(self, fake_claude) -> None:
        assert make(path=str(fake_claude)).available


class TestInvocation:
    def test_prompt_on_stdin_tools_disabled_model_configurable(
        self, fake_claude, paper, conf
    ) -> None:
        analyzer = make({"claude_model": "claude-haiku-5-5"}, str(fake_claude))
        reply = '{"topic_match": 0.7, "reasoning": "ok", "matched_topics": ["x"], "confidence": 1}'
        with patch("subprocess.run", return_value=completed(reply)) as run:
            score = analyzer.analyze_relevance(paper, conf)
        args, kwargs = run.call_args
        cmd = args[0]
        assert cmd[cmd.index("--model") + 1] == "claude-haiku-5-5"
        assert cmd[cmd.index("--tools") + 1] == ""
        assert "--print" in cmd
        assert "Conf" in kwargs["input"]  # prompt goes in on stdin, not argv
        assert score.analyzed is True
        assert score.topic_match == 0.7

    def test_disables_itself_after_repeated_failures(self, fake_claude, paper, conf) -> None:
        analyzer = make(path=str(fake_claude))
        failure = completed(returncode=1, stderr="Invalid API key · Please run /login")
        with patch("subprocess.run", return_value=failure) as run:
            for _ in range(5):
                score = analyzer.analyze_relevance(paper, conf)
        assert run.call_count == ClaudeAnalyzer.MAX_CONSECUTIVE_FAILURES
        assert not analyzer.available
        assert score.analyzed is False
        assert "login" in score.reasoning

    def test_timeout_is_a_failure_not_a_crash(self, fake_claude, paper, conf) -> None:
        analyzer = make(path=str(fake_claude))
        with patch("subprocess.run", side_effect=subprocess.TimeoutExpired("claude", 1)):
            score = analyzer.analyze_relevance(paper, conf)
        assert score.analyzed is False


class TestParsing:
    @pytest.mark.parametrize(
        "reply",
        ["no json here", "[1, 2]", '{"topic_match": "high"}', "{broken"],
    )
    def test_bad_relevance_replies_fall_back(self, reply: str) -> None:
        score = make()._parse_relevance_response(reply)
        assert score.topic_match == 0.0
        assert score.analyzed is False

    def test_relevance_is_clamped_and_topics_coerced(self) -> None:
        score = make()._parse_relevance_response(
            'Sure!\n{"topic_match": 3, "reasoning": "r", "matched_topics": "nlp"}'
        )
        assert score.topic_match == 1.0
        assert score.matched_topics == ["nlp"]

    def test_formatting_numbers_coerced(self) -> None:
        fmt = make()._parse_formatting_response(
            '{"template": "ACM", "page_limit": "8", "abstract_limit": null}', "x" * 60
        )
        assert fmt.template == "ACM"
        assert fmt.page_limit == 8
        assert fmt.abstract_limit is None
