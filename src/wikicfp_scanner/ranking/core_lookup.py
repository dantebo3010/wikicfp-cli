"""CORE conference rankings lookup."""

import csv
import logging
import re
from pathlib import Path

from ..models import CoreRank

logger = logging.getLogger(__name__)


def _normalize_name(name: str) -> str:
    """Build the same key for CSV titles and queries without joining adjacent words."""
    name = re.sub(r"[\W_]+", " ", name.lower()).strip()
    name = re.sub(r"^(?:the |annual )+", "", name)
    return re.sub(r" \d{4}$", "", name)


class CORELookup:
    """Look up CORE rankings for conferences."""

    def __init__(self, csv_path: Path | None = None):
        """Initialize CORE lookup.

        Args:
            csv_path: Path to CORE rankings CSV file
        """
        self.rankings: dict[str, CoreRank] = {}
        self._acronym_index: dict[str, CoreRank] = {}
        self._name_index: dict[str, CoreRank] = {}
        self._columns: dict[str, int] = {}
        self.path = csv_path

        if csv_path and csv_path.exists():
            self._load_rankings(csv_path)

    def _load_rankings(self, csv_path: Path) -> None:
        """Load CORE rankings from CSV file."""
        try:
            with open(csv_path, encoding="utf-8", errors="ignore") as f:
                # Try to detect CSV format
                sample = f.read(4096)
                f.seek(0)

                # Detect delimiter
                if "\t" in sample:
                    delimiter = "\t"
                elif ";" in sample:
                    delimiter = ";"
                else:
                    delimiter = ","

                reader = csv.reader(f, delimiter=delimiter)

                first_row = next(reader, None)
                header = [c.strip().lower() for c in first_row] if first_row else []
                if header and ("rank" in header or "acronym" in header or "title" in header):
                    self._columns = self._header_columns(header)
                elif first_row:
                    self._columns = self._positional_columns(first_row)
                    self._process_row(first_row)

                for row in reader:
                    self._process_row(row)

        except (OSError, csv.Error):
            # If loading fails, continue with empty rankings
            logger.warning("Could not read CORE rankings from %s", csv_path, exc_info=True)

    @staticmethod
    def _header_columns(header: list[str]) -> dict[str, int]:
        columns: dict[str, int] = {}
        for i, name in enumerate(header):
            if name in ("title", "name", "conference") and "name" not in columns:
                columns["name"] = i
            elif name == "acronym":
                columns["acronym"] = i
            elif name in ("rank", "core rank") and "rank" not in columns:
                columns["rank"] = i
        return columns

    @staticmethod
    def _positional_columns(row: list[str]) -> dict[str, int]:
        """The CORE portal export has no header: ID, Title, Acronym, Source, Rank, ..."""
        if len(row) >= 5 and row[0].strip().isdigit():
            return {"name": 1, "acronym": 2, "rank": 4}
        return {}

    def _process_row(self, row: list[str]) -> None:
        """Process a single CSV row."""
        if len(row) < 3:
            return

        cols = self._columns
        if cols and all(k in cols for k in ("acronym", "rank")) and len(row) > max(cols.values()):
            rank_cell = row[cols["rank"]].strip()
            rank = self._parse_rank(rank_cell) if rank_cell in ("A*", "A", "B", "C") else None
            acronym = row[cols["acronym"]].strip() or None
            name = row[cols["name"]].strip() if "name" in cols else None
        else:
            rank, acronym, name = self._guess_row(row)

        if rank and (acronym or name):
            if acronym:
                self._acronym_index[acronym.upper()] = rank
                # Also index without year suffix
                base_acronym = re.sub(r"\s*\d{2,4}$", "", acronym)
                if base_acronym != acronym:
                    self._acronym_index[base_acronym.upper()] = rank

            if name and (key := _normalize_name(name)):
                self._name_index[key] = rank

    def _guess_row(self, row: list[str]) -> tuple[CoreRank | None, str | None, str | None]:
        """Heuristic column detection for CSVs of unknown layout."""
        rank = None
        acronym = None
        name = None
        for cell in row:
            cell = cell.strip()
            if not cell or cell.isdigit():
                continue
            if cell in ("A*", "A", "B", "C"):
                rank = self._parse_rank(cell)
            elif 2 <= len(cell) <= 15 and " " not in cell and any(ch.isupper() for ch in cell):
                # Likely an acronym (short, no spaces, has capitals: ICML, NeurIPS)
                if not acronym:
                    acronym = cell
            elif len(cell) > 15 and not name:
                name = cell
        return rank, acronym, name

    def _parse_rank(self, rank_str: str) -> CoreRank:
        """Parse rank string to CoreRank enum."""
        rank_map = {
            "A*": CoreRank.A_STAR,
            "A": CoreRank.A,
            "B": CoreRank.B,
            "C": CoreRank.C,
        }
        return rank_map.get(rank_str, CoreRank.UNRANKED)

    def lookup(self, conference_name: str, acronym: str = "") -> CoreRank:
        """Look up CORE rank for a conference.

        Args:
            conference_name: Full conference name
            acronym: Conference acronym

        Returns:
            CoreRank enum value
        """
        # Try acronym first (more reliable)
        if acronym:
            # Clean acronym
            clean_acronym = re.sub(r"\s*\d{2,4}$", "", acronym).upper()

            if clean_acronym in self._acronym_index:
                return self._acronym_index[clean_acronym]

            # Try variations
            variations = [
                clean_acronym,
                clean_acronym.replace(" ", ""),
                clean_acronym.replace("-", ""),
            ]

            for var in variations:
                if var in self._acronym_index:
                    return self._acronym_index[var]

        # A shorter title may be part of a different conference's name.
        if conference_name:
            key = _normalize_name(conference_name)
            if key in self._name_index:
                return self._name_index[key]

        # Try extracting acronym from name
        if conference_name and not acronym:
            # Look for patterns like "Conference on X (ACRONYM)"
            match = re.search(r"\(([A-Z]{2,10})\)", conference_name)
            if match:
                extracted = match.group(1)
                if extracted in self._acronym_index:
                    return self._acronym_index[extracted]

        return CoreRank.UNRANKED

    def get_all_rankings(self) -> dict[str, CoreRank]:
        """Get all loaded rankings."""
        return {**self._acronym_index}

    @property
    def is_loaded(self) -> bool:
        """Check if rankings have been loaded."""
        return bool(self._acronym_index or self._name_index)
