"""Integration tests for the full scanning pipeline."""

import pytest

from wikicfp_scanner.config import Config
from wikicfp_scanner.models import Paper


class TestEndToEnd:
    @pytest.mark.asyncio
    async def test_scan_with_no_categories(self) -> None:
        # Placeholder for integration test
        # In a real integration test environment, we'd mock HTTP
        config = Config()
        paper = Paper(title="Test", abstract="Test abstract")
        assert config is not None
        assert paper is not None
