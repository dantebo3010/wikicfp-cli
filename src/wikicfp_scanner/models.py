"""Data models for WikiCFP Scanner."""

from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from typing import Optional


class CoreRank(Enum):
    """CORE conference ranking tiers."""

    A_STAR = "A*"
    A = "A"
    B = "B"
    C = "C"
    UNRANKED = "Unranked"

    @property
    def score(self) -> float:
        """Score for ranking algorithm (higher is better)."""
        return {
            CoreRank.A_STAR: 1.0,
            CoreRank.A: 0.8,
            CoreRank.B: 0.5,
            CoreRank.C: 0.3,
            CoreRank.UNRANKED: 0.1,
        }[self]


@dataclass
class SubmissionFormat:
    """Formatting requirements for paper submission."""

    template: str = "Unknown"
    page_limit: Optional[int] = None
    page_limit_type: str = "unknown"  # "strict", "soft", "references excluded"
    format_type: str = "unknown"  # "single-column", "double-column"
    anonymized: bool = False
    template_url: Optional[str] = None
    style_guide_url: Optional[str] = None
    file_format: str = "PDF"
    abstract_limit: Optional[int] = None
    raw_text: str = ""


@dataclass
class Conference:
    """Represents a conference from WikiCFP."""

    event_id: int
    name: str
    acronym: str
    wikicfp_url: str
    website_url: Optional[str] = None
    submission_deadline: Optional[date] = None
    notification_date: Optional[date] = None
    conference_start: Optional[date] = None
    conference_end: Optional[date] = None
    location: Optional[str] = None
    topics: list[str] = field(default_factory=list)
    cfp_text: Optional[str] = None
    core_rank: CoreRank = CoreRank.UNRANKED
    categories: list[str] = field(default_factory=list)
    submission_url: Optional[str] = None
    formatting: Optional[SubmissionFormat] = None


@dataclass
class Paper:
    """Represents user's paper for matching."""

    title: str
    abstract: str
    source_path: Optional[str] = None
    keywords: list[str] = field(default_factory=list)
    full_text: Optional[str] = None


@dataclass
class RelevanceScore:
    """Claude's analysis of paper-conference relevance."""

    topic_match: float  # 0.0 - 1.0
    reasoning: str
    matched_topics: list[str] = field(default_factory=list)
    confidence: float = 0.5  # 0.0 - 1.0


@dataclass
class RankedConference:
    """Conference with combined ranking score."""

    conference: Conference
    relevance: RelevanceScore
    deadline_score: float  # 0.0 - 1.0 (1.0 = optimal deadline)
    tier_score: float  # From CoreRank.score
    combined_score: float  # Weighted combination
