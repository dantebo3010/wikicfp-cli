"""End-to-end CLI behaviour with mocked HTTP: output, error and exit-code contract."""

import json
from datetime import date, timedelta
from pathlib import Path

import httpx
import pytest
import respx
from click.testing import CliRunner

from wikicfp_scanner import cli
from wikicfp_scanner.config import Config
from wikicfp_scanner.scrapers.base import HostRateLimiter

FIXTURES = Path(__file__).parent / "fixtures" / "wikicfp"
WIKICFP = "http://www.wikicfp.com"


@pytest.fixture(autouse=True)
def fast_config(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """No rate-limit waits or backoff sleeps, isolated cache, no Claude lookup."""
    HostRateLimiter.reset()

    def make_config() -> Config:
        cfg = Config()
        cfg.scraper.rate_limit_seconds = 0.0
        cfg.scraper.retry_backoff = 0.0
        cfg.scraper.max_retry_wait_seconds = 0.0
        cfg.claude_path = str(tmp_path / "no-claude-here")
        return cfg

    monkeypatch.setattr(cli, "Config", make_config)
    monkeypatch.setattr("wikicfp_scanner.analysis.claude_analyzer.shutil.which", lambda _p: None)


def pages_with_deadline(deadline: date) -> tuple[str, str]:
    """Fixture pages with the 'Dec 12, 2026' deadline moved to ``deadline``."""
    human = f"{deadline:%b} {deadline.day}, {deadline:%Y}"
    category = (FIXTURES / "category_page.html").read_text().replace("Dec 12, 2026", human)
    event = (
        (FIXTURES / "event_page.html")
        .read_text()
        .replace("2026-12-12T00:00:00", f"{deadline.isoformat()}T00:00:00")
        .replace("Dec 12, 2026", human)
    )
    return category, event


def run(*args: str) -> object:
    return CliRunner().invoke(cli.main, list(args))


def mock_wikicfp(deadline: date) -> None:
    category, event = pages_with_deadline(deadline)
    respx.get(url__startswith=f"{WIKICFP}/cfp/call").respond(200, text=category)
    respx.get(url__startswith=f"{WIKICFP}/cfp/servlet/event.showcfp").respond(200, text=event)
    # Conference websites: nothing useful there.
    respx.get(url__regex=r"https://[a-z0-9.]+\.org/.*").respond(404)


SCAN = ("scan", "--title", "Blockchain consensus", "--abstract", "A study.", "-c", "ml")


@respx.mock
def test_scan_json_on_stdout_without_claude() -> None:
    mock_wikicfp(date.today() + timedelta(days=30))
    result = run(*SCAN, "--output", "json")
    assert result.exit_code == 0, result.stderr
    data = json.loads(result.stdout)  # stdout is pure JSON
    # ICPM's listed deadline is in the past, so only the three others remain.
    assert {d["event_id"] for d in data} == {194196, 199941, 192038}
    blkca = next(d for d in data if d["event_id"] == 192038)
    assert blkca["website_url"] == "https://blkca2026.org/index"
    assert blkca["relevance"]["analyzed"] is False
    assert blkca["deadline"] == (date.today() + timedelta(days=30)).isoformat()
    assert "Relevance analysis skipped" in result.stderr


@respx.mock
def test_scan_defaults_to_json_when_piped() -> None:
    mock_wikicfp(date.today() + timedelta(days=30))
    result = run(*SCAN)
    assert result.exit_code == 0
    assert isinstance(json.loads(result.stdout), list)


@respx.mock
def test_scan_skips_detail_pages_for_out_of_range_listing_deadlines() -> None:
    mock_wikicfp(date.today() - timedelta(days=2))
    result = run(*SCAN, "--output", "json")
    assert result.exit_code == 0
    assert json.loads(result.stdout) == []
    detail_calls = [c for c in respx.calls if "event.showcfp" in str(c.request.url)]
    assert detail_calls == []


@respx.mock
def test_scan_csv() -> None:
    mock_wikicfp(date.today() + timedelta(days=30))
    result = run(*SCAN, "--output", "csv")
    assert result.exit_code == 0
    assert result.stdout.splitlines()[0].startswith("Rank,Acronym,Name,Deadline")


@respx.mock
def test_network_failure_exit_6_json_error() -> None:
    respx.get(url__startswith=WIKICFP).mock(side_effect=httpx.ConnectError("refused"))
    result = run(*SCAN, "--output", "json")
    assert result.exit_code == 6
    assert result.stdout == ""
    err = json.loads(result.stderr.strip().splitlines()[-1])
    assert err["error"]["code"] == "network_error"
    assert err["error"]["hint"]


@respx.mock
def test_rate_limited_exit_5() -> None:
    respx.get(url__startswith=WIKICFP).respond(429)
    result = run(*SCAN, "--output", "json")
    assert result.exit_code == 5
    assert json.loads(result.stderr.strip().splitlines()[-1])["error"]["code"] == "rate_limited"


def test_missing_input_is_usage_error_exit_2() -> None:
    result = run("scan", "--output", "json")
    assert result.exit_code == 2
    err = json.loads(result.stderr.strip())
    assert err["error"]["code"] == "usage_error"
    assert "--pdf" in err["error"]["message"]


def test_bad_option_value_is_usage_error_exit_2() -> None:
    result = run("scan", "--output", "xml")
    assert result.exit_code == 2


def test_text_mode_errors_are_plain() -> None:
    result = run("scan", "--output", "table")
    assert result.exit_code == 2
    assert result.stderr.startswith("Error:")


def test_missing_pdf_exit_4(tmp_path: Path) -> None:
    result = run("scan", "--pdf", str(tmp_path / "nope.pdf"), "--output", "json")
    assert result.exit_code == 4
    assert json.loads(result.stderr.strip())["error"]["code"] == "pdf_not_found"


def test_unreadable_pdf_exit_1(tmp_path: Path) -> None:
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"this is not a pdf")
    result = run("scan", "--pdf", str(bad), "--output", "json")
    assert result.exit_code == 1
    # Log lines may precede it; the error object is the last stderr line.
    assert json.loads(result.stderr.strip().splitlines()[-1])["error"]["code"] == "pdf_unreadable"


def test_min_greater_than_max_is_usage_error() -> None:
    result = run(*SCAN, "--min-deadline-days", "50", "--max-deadline-days", "10")
    assert result.exit_code == 2


def test_list_categories_json_when_piped() -> None:
    result = run("list-categories")
    assert "machine learning" in json.loads(result.stdout)


def test_completions_bash() -> None:
    result = run("completions", "bash")
    assert result.exit_code == 0
    assert "_WIKICFP_COMPLETE" in result.stdout


@respx.mock
def test_download_core_html_response_is_an_error(tmp_path: Path) -> None:
    respx.get(url__startswith="https://portal.core.edu.au/").respond(
        200, text="<html>login</html>", headers={"content-type": "text/html"}
    )
    out = tmp_path / "core.csv"
    result = run("download-core", "-o", str(out))
    assert result.exit_code == 1
    assert not out.exists()


@respx.mock
def test_download_core_saves_csv(tmp_path: Path) -> None:
    respx.get(url__startswith="https://portal.core.edu.au/").respond(
        200, text="1,Some Conference,SC,CORE2023,A\n", headers={"content-type": "text/csv"}
    )
    out = tmp_path / "sub" / "core.csv"
    result = run("download-core", "-o", str(out))
    assert result.exit_code == 0
    assert out.read_text().startswith("1,Some Conference")
    assert result.stdout.strip() == str(out)
