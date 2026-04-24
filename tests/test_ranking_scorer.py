"""Tests for ranking and scoring."""

from datetime import date, timedelta
from unittest.mock import MagicMock

from wikicfp_scanner.config import RankingConfig
from wikicfp_scanner.models import Conference, RelevanceScore
from wikicfp_scanner.ranking.scorer import ConferenceScorer


class TestScoreDeadline:
    def test_none_deadline(self, mock_core_lookup: MagicMock) -> None:
        scorer = ConferenceScorer(RankingConfig(), mock_core_lookup)
        assert scorer.score_deadline(None) == 0.3

    def test_past_deadline(self, mock_core_lookup: MagicMock) -> None:
        scorer = ConferenceScorer(RankingConfig(), mock_core_lookup)
        past = date.today() - timedelta(days=1)
        assert scorer.score_deadline(past) == 0.0

    def test_ideal_deadline(self, mock_core_lookup: MagicMock) -> None:
        scorer = ConferenceScorer(RankingConfig(), mock_core_lookup)
        ideal = date.today() + timedelta(days=30)
        assert scorer.score_deadline(ideal) == 1.0

    def test_too_soon(self, mock_core_lookup: MagicMock) -> None:
        scorer = ConferenceScorer(RankingConfig(), mock_core_lookup)
        too_soon = date.today() + timedelta(days=3)
        score = scorer.score_deadline(too_soon)
        assert 0.0 < score < 0.5

    def test_too_far(self, mock_core_lookup: MagicMock) -> None:
        scorer = ConferenceScorer(RankingConfig(), mock_core_lookup)
        too_far = date.today() + timedelta(days=200)
        assert scorer.score_deadline(too_far) == 0.3


class TestRankConferences:
    def test_empty_list(self, mock_core_lookup: MagicMock) -> None:
        scorer = ConferenceScorer(RankingConfig(), mock_core_lookup)
        assert scorer.rank_conferences([], {}) == []

    def test_single_conference(self, mock_core_lookup: MagicMock) -> None:
        scorer = ConferenceScorer(RankingConfig(), mock_core_lookup)
        conf = Conference(
            event_id=1,
            name="Test",
            acronym="T",
            wikicfp_url="https://example.com",
            submission_deadline=date.today() + timedelta(days=30),
        )
        relevance = {1: RelevanceScore(topic_match=0.8, reasoning="Good match")}
        ranked = scorer.rank_conferences([conf], relevance)
        assert len(ranked) == 1
        assert ranked[0].combined_score > 0.0

    def test_sorts_by_score(self, mock_core_lookup: MagicMock) -> None:
        scorer = ConferenceScorer(RankingConfig(), mock_core_lookup)
        conf1 = Conference(
            event_id=1,
            name="Low",
            acronym="L",
            wikicfp_url="https://example.com",
            submission_deadline=date.today() + timedelta(days=10),
        )
        conf2 = Conference(
            event_id=2,
            name="High",
            acronym="H",
            wikicfp_url="https://example.com",
            submission_deadline=date.today() + timedelta(days=30),
        )
        relevance = {
            1: RelevanceScore(topic_match=0.3, reasoning="Low"),
            2: RelevanceScore(topic_match=0.9, reasoning="High"),
        }
        ranked = scorer.rank_conferences([conf1, conf2], relevance)
        assert ranked[0].conference.event_id == 2
        assert ranked[1].conference.event_id == 1


class TestFilterByDeadline:
    def test_no_deadlines(self, mock_core_lookup: MagicMock) -> None:
        scorer = ConferenceScorer(RankingConfig(), mock_core_lookup)
        conf = Conference(event_id=1, name="Test", acronym="T", wikicfp_url="https://example.com")
        assert scorer.filter_by_deadline([conf]) == []

    def test_within_range(self, mock_core_lookup: MagicMock) -> None:
        scorer = ConferenceScorer(RankingConfig(), mock_core_lookup)
        conf = Conference(
            event_id=1,
            name="Test",
            acronym="T",
            wikicfp_url="https://example.com",
            submission_deadline=date.today() + timedelta(days=30),
        )
        assert scorer.filter_by_deadline([conf]) == [conf]

    def test_outside_range(self, mock_core_lookup: MagicMock) -> None:
        scorer = ConferenceScorer(RankingConfig(), mock_core_lookup)
        conf = Conference(
            event_id=1,
            name="Test",
            acronym="T",
            wikicfp_url="https://example.com",
            submission_deadline=date.today() + timedelta(days=200),
        )
        assert scorer.filter_by_deadline([conf]) == []
