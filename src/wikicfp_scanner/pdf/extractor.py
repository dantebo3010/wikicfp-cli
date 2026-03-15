"""PDF text extraction for academic papers."""

import re
from pathlib import Path
from typing import Optional

from ..models import Paper


class PDFExtractor:
    """Extract text from academic PDF papers."""

    def extract(self, pdf_path: str | Path) -> Paper:
        """Extract title, abstract, and full text from PDF.

        Args:
            pdf_path: Path to PDF file

        Returns:
            Paper object with extracted content

        Raises:
            FileNotFoundError: If PDF file doesn't exist
        """
        path = Path(pdf_path)

        if not path.exists():
            raise FileNotFoundError(f"PDF not found: {path}")

        # Try pdfplumber first (better for structured content)
        try:
            return self._extract_with_pdfplumber(path)
        except Exception:
            # Fallback to pypdf
            return self._extract_with_pypdf(path)

    def _extract_with_pdfplumber(self, path: Path) -> Paper:
        """Extract using pdfplumber (preferred for layout awareness)."""
        import pdfplumber

        with pdfplumber.open(path) as pdf:
            full_text = ""
            first_page_text = ""

            for i, page in enumerate(pdf.pages):
                page_text = page.extract_text() or ""
                full_text += page_text + "\n"

                if i == 0:
                    first_page_text = page_text

            title = self._extract_title(first_page_text)
            abstract = self._extract_abstract(full_text)
            keywords = self._extract_keywords(full_text)

            return Paper(
                title=title,
                abstract=abstract,
                source_path=str(path),
                keywords=keywords,
                full_text=full_text[:50000],  # Limit for Claude
            )

    def _extract_with_pypdf(self, path: Path) -> Paper:
        """Fallback extraction using pypdf."""
        from pypdf import PdfReader

        reader = PdfReader(path)
        full_text = ""
        first_page_text = ""

        for i, page in enumerate(reader.pages):
            page_text = page.extract_text() or ""
            full_text += page_text + "\n"

            if i == 0:
                first_page_text = page_text

        title = self._extract_title(first_page_text)
        abstract = self._extract_abstract(full_text)
        keywords = self._extract_keywords(full_text)

        return Paper(
            title=title,
            abstract=abstract,
            source_path=str(path),
            keywords=keywords,
            full_text=full_text[:50000],
        )

    def _extract_title(self, first_page: str) -> str:
        """Extract title from first page (usually first significant line)."""
        lines = first_page.strip().split("\n")

        # Skip common headers and find first substantial line
        skip_patterns = [
            r"^abstract\b",
            r"^arxiv\b",
            r"^proceedings\b",
            r"^journal\b",
            r"^volume\b",
            r"^issue\b",
            r"^\d+$",
            r"^page\s*\d+",
            r"^copyright\b",
            r"^doi\b",
            r"^https?://",
        ]

        for line in lines:
            line = line.strip()
            if not line:
                continue

            # Skip short lines (likely headers/footers)
            if len(line) < 10:
                continue

            # Skip lines matching skip patterns
            line_lower = line.lower()
            if any(re.match(pattern, line_lower) for pattern in skip_patterns):
                continue

            # This is likely the title
            return line[:200]  # Reasonable title limit

        return "Untitled Paper"

    def _extract_abstract(self, text: str) -> str:
        """Extract abstract section."""
        # Look for Abstract section with various patterns
        patterns = [
            # Standard "Abstract" heading
            r"abstract[:\s]*\n+(.*?)(?=\n\s*(?:1\.?\s*)?introduction|\n\s*keywords?|\n\s*\d+\.\s+\w)",
            # Abstract with separator line
            r"abstract\s*\n[-=]+\n(.*?)(?=\n\s*(?:1\.?\s*)?introduction|\n\s*keywords?)",
            # Just "Abstract:" on same line
            r"abstract[:\s]+(.*?)(?=\n\s*(?:1\.?\s*)?introduction|\n\n\n)",
        ]

        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE | re.DOTALL)
            if match:
                abstract = match.group(1).strip()
                # Clean up whitespace
                abstract = re.sub(r"\s+", " ", abstract)
                if len(abstract) > 100:  # Reasonable abstract length
                    return abstract[:2000]

        # Fallback: first substantial paragraph after title
        paragraphs = text.split("\n\n")
        for para in paragraphs[1:5]:  # Skip first (likely title)
            para = para.strip()
            para = re.sub(r"\s+", " ", para)
            if len(para) > 200:
                return para[:2000]

        return ""

    def _extract_keywords(self, text: str) -> list[str]:
        """Extract keywords section if present."""
        patterns = [
            r"keywords?[:\s]*\n?(.*?)(?=\n\s*(?:1\.?\s*)?introduction|\n\n)",
            r"index\s+terms?[:\s]*\n?(.*?)(?=\n\s*(?:1\.?\s*)?introduction|\n\n)",
        ]

        for pattern in patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                keywords_text = match.group(1)
                # Split on common delimiters
                keywords = re.split(r"[,;•·\n]", keywords_text)
                cleaned = [k.strip() for k in keywords if k.strip() and len(k.strip()) < 50]
                return cleaned[:10]

        return []


def create_paper_from_text(title: str, abstract: str, keywords: Optional[list[str]] = None) -> Paper:
    """Create a Paper object from text input.

    Args:
        title: Paper title
        abstract: Paper abstract
        keywords: Optional list of keywords

    Returns:
        Paper object
    """
    return Paper(
        title=title,
        abstract=abstract,
        keywords=keywords or [],
    )
