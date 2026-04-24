"""Tests for CLI commands."""

from unittest.mock import MagicMock, patch

from click.testing import CliRunner

from wikicfp_scanner.cli import main


class TestCLI:
    def test_version(self) -> None:
        runner = CliRunner()
        result = runner.invoke(main, ["--version"])
        assert result.exit_code == 0
        assert "version" in result.output.lower()

    def test_list_categories(self) -> None:
        runner = CliRunner()
        result = runner.invoke(main, ["list-categories"])
        assert result.exit_code == 0
        assert "machine learning" in result.output

    def test_scan_requires_input(self) -> None:
        runner = CliRunner()
        result = runner.invoke(main, ["scan"])
        assert result.exit_code != 0
        assert "Provide either --pdf or both --title and --abstract" in result.output

    def test_clear_cache(self) -> None:
        runner = CliRunner()
        result = runner.invoke(main, ["clear-cache"])
        assert result.exit_code == 0
        assert "Cache cleared" in result.output

    def test_mcp_command(self) -> None:
        runner = CliRunner()
        with patch("wikicfp_scanner.mcp_server.create_mcp_server") as mock_create:
            mock_server = MagicMock()
            mock_create.return_value = mock_server
            result = runner.invoke(main, ["mcp"])
            assert result.exit_code == 0
            assert "Starting MCP" in result.output
            mock_server.run.assert_called_once_with(transport="stdio")
