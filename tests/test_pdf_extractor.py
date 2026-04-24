"""Tests for PDF extraction."""

from unittest.mock import MagicMock, patch

import pytest

from wikicfp_scanner.models import Paper
from wikicfp_scanner.pdf.extractor import PDFExtractor, create_paper_from_text


class TestPDFExtractor:
    def test_extract_file_not_found(self) -> None:
        extractor = PDFExtractor()
        with pytest.raises(FileNotFoundError):
            extractor.extract("/nonexistent/paper.pdf")

    def test_extract_with_pdfplumber(self) -> None:
        extractor = PDFExtractor()
        mock_page = MagicMock()
        mock_page.extract_text.return_value = (
            "Title Line\n\n"
            "Abstract:\n\n"
            "This is the abstract text. It is long enough to be recognized.\n\n"
            "1 Introduction\n\n"
            "Keywords: ML, AI"
        )
        mock_pdf = MagicMock()
        mock_pdf.pages = [mock_page]

        mock_plumber = MagicMock()
        mock_plumber.open.return_value.__enter__.return_value = mock_pdf

        with (
            patch.dict("sys.modules", {"pdfplumber": mock_plumber}),
            patch("pathlib.Path.exists", return_value=True),
        ):
            paper = extractor.extract("dummy.pdf")

        assert isinstance(paper, Paper)
        assert paper.title == "Title Line"
        assert paper.full_text != ""

    def test_create_paper_from_text(self) -> None:
        paper = create_paper_from_text("Title", "Abstract", ["k1", "k2"])
        assert paper.title == "Title"
        assert paper.abstract == "Abstract"
        assert paper.keywords == ["k1", "k2"]

    def test_create_paper_from_text_defaults(self) -> None:
        paper = create_paper_from_text("Title", "Abstract")
        assert paper.keywords == []
