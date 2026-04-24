"""Tests for data models."""

from wikicfp_scanner.models import Conference, CoreRank, Paper, RelevanceScore, SubmissionFormat


class TestCoreRank:
    def test_core_rank_scores(self) -> None:
        assert CoreRank.A_STAR.score == 1.0
        assert CoreRank.A.score == 0.8
        assert CoreRank.B.score == 0.5
        assert CoreRank.C.score == 0.3
        assert CoreRank.UNRANKED.score == 0.1

    def test_core_rank_values(self) -> None:
        assert CoreRank.A_STAR.value == "A*"
        assert CoreRank.A.value == "A"


class TestPaper:
    def test_paper_creation(self) -> None:
        paper = Paper(
            title="Test Title",
            abstract="Test abstract",
            keywords=["kw1", "kw2"],
        )
        assert paper.title == "Test Title"
        assert paper.abstract == "Test abstract"
        assert paper.keywords == ["kw1", "kw2"]

    def test_paper_defaults(self) -> None:
        paper = Paper(title="T", abstract="A")
        assert paper.keywords == []
        assert paper.source_path is None
        assert paper.full_text is None


class TestConference:
    def test_conference_creation(self) -> None:
        conf = Conference(
            event_id=1,
            name="Test Conf",
            acronym="TC",
            wikicfp_url="https://example.com",
        )
        assert conf.event_id == 1
        assert conf.acronym == "TC"
        assert conf.core_rank == CoreRank.UNRANKED
        assert conf.categories == []


class TestRelevanceScore:
    def test_relevance_score_creation(self) -> None:
        score = RelevanceScore(
            topic_match=0.5,
            reasoning="Test",
            matched_topics=["a", "b"],
            confidence=0.8,
        )
        assert score.topic_match == 0.5
        assert score.confidence == 0.8

    def test_relevance_score_defaults(self) -> None:
        score = RelevanceScore(topic_match=0.5, reasoning="Test")
        assert score.matched_topics == []
        assert score.confidence == 0.5


class TestSubmissionFormat:
    def test_submission_format_defaults(self) -> None:
        fmt = SubmissionFormat()
        assert fmt.template == "Unknown"
        assert fmt.page_limit is None
        assert fmt.anonymized is False
