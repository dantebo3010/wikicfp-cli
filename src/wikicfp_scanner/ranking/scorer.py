"""Combined ranking algorithm for conferences."""

import logging
from datetime import date

from ..config import RankingConfig
from ..models import Conference, RankedConference, RelevanceScore
from .core_lookup import CORELookup

logger = logging.getLogger(__name__)


class ConferenceScorer:
    """Calculate combined ranking scores for conferences."""

    def __init__(self, config: RankingConfig, core_lookup: CORELookup) -> None:
        """Initialize scorer.

        Args:
            config: Ranking configuration with weights and parameters
            core_lookup: CORE rankings lookup instance
        """
        self.config = config
        self.core_lookup = core_lookup

    def score_deadline(self, deadline: date | None) -> float:
        """Score deadline proximity.

        Args:
            deadline: Submission deadline date

        Returns:
            Score between 0.0 and 1.0 (1.0 = optimal deadline)
        """
        if deadline is None:
            return 0.3  # Unknown deadline gets modest score

        today = date.today()
        days_until = (deadline - today).days

        # Past deadline
        if days_until < 0:
            return 0.0

        # Too soon (less than min days)
        if days_until < self.config.min_deadline_days:
            return days_until / self.config.min_deadline_days * 0.5

        # Too far (more than max days)
        if days_until > self.config.max_deadline_days:
            return 0.3

        # Optimal range: bell curve around ideal_deadline_days
        ideal = self.config.ideal_deadline_days
        min_days = self.config.min_deadline_days
        max_days = self.config.max_deadline_days

        if days_until <= ideal:
            # Ramp up to optimal
            progress = (days_until - min_days) / (ideal - min_days)
            return 0.5 + 0.5 * progress
        else:
            # Ramp down from optimal
            progress = (days_until - ideal) / (max_days - ideal)
            return 1.0 - 0.7 * progress

    def rank_conferences(
        self,
        conferences: list[Conference],
        relevance_scores: dict[int, RelevanceScore],
    ) -> list[RankedConference]:
        """Rank conferences by combined score.

        Args:
            conferences: List of conferences to rank
            relevance_scores: Map of event_id to RelevanceScore

        Returns:
            List of RankedConference sorted by combined score (descending)
        """
        ranked = []

        for conf in conferences:
            relevance = relevance_scores.get(conf.event_id)
            if not relevance:
                continue

            # Get component scores
            topic_score = relevance.topic_match
            deadline_score = self.score_deadline(conf.submission_deadline)

            # Look up CORE rank
            conf.core_rank = self.core_lookup.lookup(conf.name, conf.acronym)
            tier_score = conf.core_rank.score

            # Combined weighted score
            combined = (
                self.config.topic_weight * topic_score
                + self.config.deadline_weight * deadline_score
                + self.config.tier_weight * tier_score
            )

            ranked.append(
                RankedConference(
                    conference=conf,
                    relevance=relevance,
                    deadline_score=deadline_score,
                    tier_score=tier_score,
                    combined_score=combined,
                )
            )

        # Sort by combined score descending
        ranked.sort(key=lambda x: x.combined_score, reverse=True)

        logger.info("Ranked %d conferences", len(ranked))
        return ranked

    def filter_by_deadline(
        self,
        conferences: list[Conference],
        min_days: int | None = None,
        max_days: int | None = None,
    ) -> list[Conference]:
        """Filter conferences by deadline range.

        Args:
            conferences: List of conferences to filter
            min_days: Minimum days until deadline (default from config)
            max_days: Maximum days until deadline (default from config)

        Returns:
            Filtered list of conferences
        """
        min_days = min_days if min_days is not None else self.config.min_deadline_days
        max_days = max_days if max_days is not None else self.config.max_deadline_days

        today = date.today()
        filtered = []

        for conf in conferences:
            if conf.submission_deadline is None:
                continue

            days_until = (conf.submission_deadline - today).days

            if min_days <= days_until <= max_days:
                filtered.append(conf)

        logger.info(
            "Filtered %d conferences to %d with deadlines in %d-%d days",
            len(conferences),
            len(filtered),
            min_days,
            max_days,
        )
        return filtered
