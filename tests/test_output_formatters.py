"""Tests for output formatters."""

import json

import pytest

from wikicfp_scanner.models import (
    Conference,
    CoreRank,
    RankedConference,
    RelevanceScore,
    SubmissionFormat,
)
from wikicfp_scanner.output.formatters import OutputFormatter


class TestOutputFormatter:
    @pytest.fixture
    def ranked_conferences(self) -> list[RankedConference]:
        conf = Conference(
            event_id=1,
            name="Test Conference",
            acronym="TC",
            wikicfp_url="https://example.com",
            submission_deadline=None,
            core_rank=CoreRank.A,
            formatting=SubmissionFormat(template="IEEE", page_limit=10),
        )
        rel = RelevanceScore(topic_match=0.8, reasoning="Good match")
        return [
            RankedConference(
                conference=conf,
                relevance=rel,
                deadline_score=0.5,
                tier_score=0.8,
                combined_score=0.75,
            )
        ]

    def test_format_json(self, ranked_conferences: list[RankedConference]) -> None:
        formatter = OutputFormatter()
        result = formatter.format_json(ranked_conferences)
        data = json.loads(result)
        assert len(data) == 1
        assert data[0]["rank"] == 1
        assert data[0]["acronym"] == "TC"

    def test_format_csv(self, ranked_conferences: list[RankedConference]) -> None:
        formatter = OutputFormatter()
        result = formatter.format_csv(ranked_conferences)
        lines = result.strip().split("\n")
        assert len(lines) == 2
        assert "Rank" in lines[0]
        assert "TC" in lines[1]
