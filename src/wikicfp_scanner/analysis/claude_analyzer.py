"""Relevance and formatting analysis through the Claude Code CLI (``claude -p``)."""

import json
import logging
import re
import shutil
import subprocess
from pathlib import Path

from ..config import Config
from ..models import Conference, Paper, RelevanceScore, SubmissionFormat

logger = logging.getLogger(__name__)

# Characters that should not appear in a safe executable path
_UNSAFE_PATH_CHARS = re.compile(r"[;|&$()`\"'\n\r<>]")


def _optional_int(value: object) -> int | None:
    """Coerce a model-supplied number ("8", 8.0, null) to int or None."""
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(float(str(value)))
    except ValueError:
        return None


class ClaudeUnavailableError(RuntimeError):
    """Raised by ``ClaudeAnalyzer.require()`` when Claude cannot be used."""


class ClaudeAnalyzer:
    """Analyze paper-conference relevance with the Claude Code CLI (``claude -p``).

    Never raises from the analysis methods: if the CLI is missing, not signed
    in, or keeps failing, it falls back to neutral scores marked
    ``analyzed=False`` so the scan still completes.
    """

    # Stop calling Claude after this many consecutive failures.
    MAX_CONSECUTIVE_FAILURES = 2

    def __init__(self, config: Config):
        self.config = config
        self.relevance_model = config.claude_model
        self.formatting_model = config.claude_formatting_model
        self.timeout = config.claude_timeout_seconds
        self.claude_path: str | None = None
        self.unavailable_reason: str | None = None
        self._consecutive_failures = 0

        if not config.use_claude:
            self.unavailable_reason = "Claude analysis disabled (--no-ai)"
            return
        try:
            self.claude_path = self._find_claude()
        except RuntimeError as e:
            self.unavailable_reason = str(e)
            logger.warning("%s; continuing without relevance analysis", e)

    @property
    def available(self) -> bool:
        return self.claude_path is not None and self.unavailable_reason is None

    def require(self) -> None:
        """Raise ``ClaudeUnavailableError`` if Claude cannot be used."""
        if not self.available:
            raise ClaudeUnavailableError(self.unavailable_reason or "Claude unavailable")

    def _find_claude(self) -> str:
        """Find claude CLI executable."""
        # Check configured path
        path = self.config.claude_path
        resolved = shutil.which(path)
        if resolved:
            return self._validate_path(resolved)

        # Try common locations
        candidates = [
            "claude",
            "/usr/local/bin/claude",
            str(Path.home() / ".local/bin/claude"),
            str(Path.home() / ".claude/bin/claude"),
        ]

        for candidate in candidates:
            resolved = shutil.which(candidate)
            if resolved:
                return self._validate_path(resolved)

        raise RuntimeError(
            "Claude CLI not found. Install Claude Code or set the CLAUDE_PATH environment variable."
        )

    def _validate_path(self, path: str) -> str:
        """Validate that the resolved path is a safe executable.

        Raises:
            RuntimeError: If the path is not safe.
        """
        if _UNSAFE_PATH_CHARS.search(path):
            raise RuntimeError(f"Unsafe characters detected in Claude CLI path: {path}")

        p = Path(path)
        if not p.exists():
            raise RuntimeError(f"Claude CLI path does not exist: {path}")
        if not p.is_file():
            raise RuntimeError(f"Claude CLI path is not a file: {path}")

        return str(p.resolve())

    def _command(self, model: str) -> list[str]:
        """Build the ``claude`` invocation. The prompt goes in on stdin.

        ``--tools ""`` disables every built-in tool: the prompt contains text
        scraped from the web, so the model must not be able to act on it.
        """
        assert self.claude_path is not None
        return [
            self.claude_path,
            "--print",
            "--output-format",
            "text",
            "--model",
            model,
            "--no-session-persistence",
            "--tools",
            "",
        ]

    def _run(self, prompt: str, model: str, what: str) -> str | None:
        """Run one prompt through Claude. Returns stdout, or None on failure."""
        if not self.available:
            return None
        try:
            result = subprocess.run(
                self._command(model),
                input=prompt,
                capture_output=True,
                text=True,
                timeout=self.timeout,
            )
        except subprocess.TimeoutExpired:
            self._record_failure(f"{what} timed out after {self.timeout:.0f}s")
            return None
        except OSError as e:
            self._record_failure(f"could not run Claude CLI: {e}")
            return None

        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "").strip()[:200]
            self._record_failure(f"Claude CLI exited {result.returncode}: {detail}")
            return None

        self._consecutive_failures = 0
        return result.stdout

    def _record_failure(self, reason: str) -> None:
        self._consecutive_failures += 1
        logger.warning("Claude call failed: %s", reason)
        if self._consecutive_failures >= self.MAX_CONSECUTIVE_FAILURES:
            self.unavailable_reason = reason
            logger.warning(
                "Disabling Claude analysis after %d consecutive failures",
                self._consecutive_failures,
            )

    def analyze_relevance(self, paper: Paper, conference: Conference) -> RelevanceScore:
        """Score how well ``paper`` fits ``conference`` (0.0-1.0) using Claude."""
        if not self.available:
            return self._default_score(self.unavailable_reason or "Claude unavailable")
        output = self._run(
            self._build_relevance_prompt(paper, conference),
            self.relevance_model,
            f"relevance analysis for {conference.acronym}",
        )
        if output is None:
            return self._default_score(self.unavailable_reason or "Claude call failed")
        return self._parse_relevance_response(output)

    def extract_formatting(self, guidelines_text: str) -> SubmissionFormat:
        """Extract formatting requirements from author guidelines text."""
        if not guidelines_text or len(guidelines_text) < 50:
            return SubmissionFormat()
        if not self.available:
            return SubmissionFormat(raw_text=guidelines_text[:500])
        output = self._run(
            self._build_formatting_prompt(guidelines_text),
            self.formatting_model,
            "formatting extraction",
        )
        if output is None:
            return SubmissionFormat(raw_text=guidelines_text[:500])
        return self._parse_formatting_response(output, guidelines_text)

    def _build_relevance_prompt(self, paper: Paper, conference: Conference) -> str:
        """Build analysis prompt for relevance scoring."""
        topics_str = ", ".join(conference.topics[:10]) if conference.topics else "Not specified"
        cfp_summary = (conference.cfp_text or "")[:1500]

        return f"""Analyze the relevance of this academic paper to the conference.

## Paper
Title: {paper.title}
Abstract: {paper.abstract[:1000]}
Keywords: {", ".join(paper.keywords) if paper.keywords else "Not specified"}

## Conference
Name: {conference.name}
Acronym: {conference.acronym}
Topics: {topics_str}
CFP Summary: {cfp_summary}

## Task
Analyze how well this paper matches the conference scope.

Respond with ONLY valid JSON in this exact format (no other text):
{{
    "topic_match": <float between 0.0 and 1.0>,
    "reasoning": "<brief 1-2 sentence explanation>",
    "matched_topics": ["<topic1>", "<topic2>"],
    "confidence": <float between 0.0 and 1.0>
}}

Scoring guide for topic_match:
- 0.0-0.3: Paper is not relevant to conference scope
- 0.3-0.6: Paper has some overlap but is not a primary fit
- 0.6-0.8: Paper is a good fit for the conference
- 0.8-1.0: Paper is an excellent fit for core conference topics"""

    def _build_formatting_prompt(self, guidelines_text: str) -> str:
        """Build prompt for formatting extraction."""
        return f"""Extract paper submission formatting requirements from this text.

Text:
{guidelines_text[:5000]}

Respond with ONLY valid JSON in this exact format (no other text):
{{
    "template": "<template name like IEEE, ACM, Springer LNCS, NeurIPS, ICML, or Custom>",
    "page_limit": <integer or null if not specified>,
    "page_limit_type": "<strict, soft, or references_excluded>",
    "format_type": "<single-column or double-column>",
    "anonymized": <true or false>,
    "template_url": "<URL to template download or null>",
    "file_format": "<PDF, Word, or LaTeX>",
    "abstract_limit": <word limit integer or null>
}}

If information is not found, use null for optional fields and "Unknown" for template."""

    def _parse_relevance_response(self, response: str) -> RelevanceScore:
        """Parse Claude's relevance analysis response."""
        try:
            # Find JSON in response
            json_match = re.search(r"\{[\s\S]*\}", response)
            if not json_match:
                logger.warning("No JSON found in Claude relevance response")
                return self._default_score("No JSON found in response")

            data = json.loads(json_match.group())
            if not isinstance(data, dict):
                raise TypeError("expected a JSON object")
            matched = data.get("matched_topics") or []
            if not isinstance(matched, list):
                matched = [matched]

            return RelevanceScore(
                topic_match=max(0.0, min(1.0, float(data.get("topic_match", 0.0)))),
                reasoning=str(data.get("reasoning", ""))[:500],
                matched_topics=[str(t) for t in matched][:10],
                confidence=max(0.0, min(1.0, float(data.get("confidence", 0.5)))),
            )

        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as e:
            logger.warning("Failed to parse Claude relevance response: %s", e)
            return self._default_score(f"Parse error: {e}")

    def _parse_formatting_response(self, response: str, original_text: str) -> SubmissionFormat:
        """Parse Claude's formatting extraction response."""
        try:
            # Find JSON in response
            json_match = re.search(r"\{[\s\S]*\}", response)
            if not json_match:
                logger.warning("No JSON found in Claude formatting response")
                return SubmissionFormat(raw_text=original_text[:500])

            data = json.loads(json_match.group())
            if not isinstance(data, dict):
                raise TypeError("expected a JSON object")

            return SubmissionFormat(
                template=str(data.get("template") or "Unknown"),
                page_limit=_optional_int(data.get("page_limit")),
                page_limit_type=str(data.get("page_limit_type", "unknown")),
                format_type=str(data.get("format_type", "unknown")),
                anonymized=bool(data.get("anonymized", False)),
                template_url=data.get("template_url"),
                file_format=str(data.get("file_format", "PDF")),
                abstract_limit=_optional_int(data.get("abstract_limit")),
                raw_text=original_text[:500],
            )

        except (json.JSONDecodeError, KeyError, TypeError, ValueError):
            logger.warning("Failed to parse Claude formatting response")
            return SubmissionFormat(raw_text=original_text[:500])

    def _default_score(self, reason: str) -> RelevanceScore:
        """Return default score when analysis fails."""
        return RelevanceScore(
            topic_match=0.0,
            reasoning=f"Analysis unavailable: {reason}",
            matched_topics=[],
            confidence=0.0,
            analyzed=False,
        )
