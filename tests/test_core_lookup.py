"""CORE rankings CSV loading."""

from pathlib import Path

import pytest

from wikicfp_scanner.models import CoreRank
from wikicfp_scanner.ranking.core_lookup import CORELookup

FIXTURE = Path(__file__).parent / "fixtures" / "core_rankings.csv"


def test_headered_csv() -> None:
    lookup = CORELookup(FIXTURE)
    assert lookup.lookup("", "ICML 2026") == CoreRank.A_STAR
    assert lookup.lookup("", "NeurIPS") == CoreRank.A_STAR
    assert lookup.lookup("International Conference on Learning Representations") == CoreRank.A


@pytest.mark.parametrize(
    "name",
    [
        "International Conference on Machine Learning and Cybernetics",
        "Machine Learning",
        "Conference on Learning",
    ],
)
def test_partial_names_do_not_inherit_a_rank(name: str) -> None:
    assert CORELookup(FIXTURE).lookup(name) == CoreRank.UNRANKED


def test_normalize_query_name() -> None:
    name = "  The Annual INTERNATIONAL  Conference on Machine-Learning (2026) "
    assert CORELookup(FIXTURE).lookup(name) == CoreRank.A_STAR


def test_normalize_csv_name(tmp_path: Path) -> None:
    csv_file = tmp_path / "core.csv"
    csv_file.write_text("Conference,Acronym,Rank\nAnnual Data-Science Symposium 2025,DSS,B\n")
    lookup = CORELookup(csv_file)
    assert lookup.lookup("Data Science Symposium") == CoreRank.B
    assert lookup.lookup("Data Science Symposium Workshops") == CoreRank.UNRANKED


def test_core_portal_export_without_header(tmp_path: Path) -> None:
    # The portal export starts with a numeric ID column and has no header row.
    csv_file = tmp_path / "core.csv"
    csv_file.write_text(
        '1234,"International Conference on Machine Learning",ICML,CORE2023,A*,Yes,4611,,\n'
        '77,"Australasian Database Conference",ADC,CORE2023,B,No,4605,,\n'
    )
    lookup = CORELookup(csv_file)
    assert lookup.lookup("", "ICML") == CoreRank.A_STAR
    assert lookup.lookup("", "ADC 2026") == CoreRank.B
    assert lookup.lookup("", "1234") == CoreRank.UNRANKED


def test_missing_file_is_empty(tmp_path: Path) -> None:
    lookup = CORELookup(tmp_path / "nope.csv")
    assert not lookup.is_loaded
    assert lookup.lookup("Anything", "X") == CoreRank.UNRANKED
