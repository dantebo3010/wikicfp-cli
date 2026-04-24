"""Claude Code subprocess integration for analysis."""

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


class ClaudeAnalyzer:
    """Analyze paper-conference relevance using Claude Code subprocess."""

    def __init__(self, config: Config):
        self.config = config
        self.claude_path = self._find_claude()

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
            "Claude CLI not found. "
            "Please install Claude Code or set CLAUDE_PATH environment variable."
        )

    def _validate_path(self, path: str) -> str:
        """Validate that the resolved path is a safe executable.

        Args:
            path: Path to validate.

        Returns:
            The validated path.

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

    def analyze_relevance(self, paper: Paper, conference: Conference) -> RelevanceScore:
        """Analyze if a paper is relevant to a conference using Claude.

        Args:
            paper: Paper to analyze
            conference: Conference to match against

        Returns:
            RelevanceScore with topic match and reasoning
        """
        prompt = self._build_relevance_prompt(paper, conference)

        try:
            result = subprocess.run(
                [
                    self.claude_path,
                    "--print",
                    "--output-format",
                    "text",
                    "--model",
                    "sonnet",
                    "-p",
                    prompt,
                ],
                capture_output=True,
                text=True,
                timeout=60,
            )

            if result.returncode != 0:
                logger.warning(
                    "Claude relevance analysis failed for %s: %s",
                    conference.acronym,
                    result.stderr[:200],
                )
                return self._default_score(f"Claude error: {result.stderr[:200]}")

            return self._parse_relevance_response(result.stdout)

        except subprocess.TimeoutExpired:
            logger.warning("Claude relevance analysis timed out for %s", conference.acronym)
            return self._default_score("Analysis timed out")
        except FileNotFoundError:
            logger.error("Claude CLI not found at %s", self.claude_path)
            return self._default_score("Claude CLI not found")
        except Exception as e:
            logger.exception(
                "Unexpected error during relevance analysis for %s", conference.acronym
            )
            return self._default_score(str(e)[:200])

    def extract_formatting(self, guidelines_text: str) -> SubmissionFormat:
        """Extract formatting requirements from author guidelines text.

        Args:
            guidelines_text: Text content of author guidelines page

        Returns:
            SubmissionFormat with extracted requirements
        """
        if not guidelines_text or len(guidelines_text) < 50:
            return SubmissionFormat()

        prompt = self._build_formatting_prompt(guidelines_text)

        try:
            result = subprocess.run(
                [
                    self.claude_path,
                    "--print",
                    "--output-format",
                    "text",
                    "--model",
                    "haiku",  # Use faster model for formatting extraction
                    "-p",
                    prompt,
                ],
                capture_output=True,
                text=True,
                timeout=45,
            )

            if result.returncode != 0:
                logger.warning("Claude formatting extraction failed: %s", result.stderr[:200])
                return SubmissionFormat(raw_text=guidelines_text[:500])

            return self._parse_formatting_response(result.stdout, guidelines_text)

        except Exception:
            logger.exception("Unexpected error during formatting extraction")
            return SubmissionFormat(raw_text=guidelines_text[:500])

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

            return RelevanceScore(
                topic_match=max(0.0, min(1.0, float(data.get("topic_match", 0.0)))),
                reasoning=str(data.get("reasoning", ""))[:500],
                matched_topics=list(data.get("matched_topics", []))[:10],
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

            return SubmissionFormat(
                template=str(data.get("template", "Unknown")),
                page_limit=data.get("page_limit"),
                page_limit_type=str(data.get("page_limit_type", "unknown")),
                format_type=str(data.get("format_type", "unknown")),
                anonymized=bool(data.get("anonymized", False)),
                template_url=data.get("template_url"),
                file_format=str(data.get("file_format", "PDF")),
                abstract_limit=data.get("abstract_limit"),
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
        )
