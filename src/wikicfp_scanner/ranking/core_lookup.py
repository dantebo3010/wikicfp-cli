"""CORE conference rankings lookup."""

import csv
import re
from pathlib import Path
from typing import Optional

from ..models import CoreRank


class CORELookup:
    """Look up CORE rankings for conferences."""

    def __init__(self, csv_path: Optional[Path] = None):
        """Initialize CORE lookup.

        Args:
            csv_path: Path to CORE rankings CSV file
        """
        self.rankings: dict[str, CoreRank] = {}
        self._acronym_index: dict[str, CoreRank] = {}
        self._name_index: dict[str, CoreRank] = {}

        if csv_path and csv_path.exists():
            self._load_rankings(csv_path)

    def _load_rankings(self, csv_path: Path) -> None:
        """Load CORE rankings from CSV file."""
        try:
            with open(csv_path, "r", encoding="utf-8", errors="ignore") as f:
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

                # Skip header if present
                first_row = next(reader, None)
                if first_row and any(
                    header in first_row[0].lower() for header in ["title", "name", "acronym", "id"]
                ):
                    pass  # Header row, continue
                else:
                    # Not a header, process this row
                    if first_row:
                        self._process_row(first_row)

                for row in reader:
                    self._process_row(row)

        except Exception:
            # If loading fails, continue with empty rankings
            pass

    def _process_row(self, row: list[str]) -> None:
        """Process a single CSV row."""
        if len(row) < 3:
            return

        # Try to identify columns
        # Common formats:
        # 1. ID, Title, Acronym, Source, Rank
        # 2. Title, Acronym, Rank
        # 3. Acronym, Title, Rank

        rank = None
        acronym = None
        name = None

        for i, cell in enumerate(row):
            cell = cell.strip()

            # Check if this is a rank
            if cell in ("A*", "A", "B", "C"):
                rank = self._parse_rank(cell)
            elif cell.upper() == cell and len(cell) <= 15 and len(cell) >= 2:
                # Likely an acronym (all caps, reasonable length)
                if not acronym:
                    acronym = cell
            elif len(cell) > 15 and not cell.isdigit():
                # Likely a conference name
                if not name:
                    name = cell

        if rank and (acronym or name):
            if acronym:
                self._acronym_index[acronym.upper()] = rank
                # Also index without year suffix
                base_acronym = re.sub(r"\s*\d{2,4}$", "", acronym)
                if base_acronym != acronym:
                    self._acronym_index[base_acronym.upper()] = rank

            if name:
                self._name_index[name.lower()] = rank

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

        # Try full name
        if conference_name:
            name_lower = conference_name.lower()

            # Direct lookup
            if name_lower in self._name_index:
                return self._name_index[name_lower]

            # Partial match
            for indexed_name, rank in self._name_index.items():
                if indexed_name in name_lower or name_lower in indexed_name:
                    return rank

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
