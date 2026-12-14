"""Error codes and exit codes shared by the CLI and the MCP server."""

from __future__ import annotations

from typing import Any

# Exit codes (documented in documentation/docs/cli-reference.md).
EXIT_OK = 0
EXIT_ERROR = 1  # general / upstream error
EXIT_USAGE = 2  # bad arguments
EXIT_CONFIG = 3  # missing or unusable configuration / prerequisite
EXIT_NOT_FOUND = 4  # requested resource does not exist
EXIT_RATE_LIMITED = 5  # upstream rate limit (HTTP 429) after retries
EXIT_NETWORK = 6  # connection failure or timeout after retries

# FetchFailure.kind -> (error code, exit code)
FETCH_FAILURE_EXITS: dict[str, tuple[str, int]] = {
    "rate_limited": ("rate_limited", EXIT_RATE_LIMITED),
    "network": ("network_error", EXIT_NETWORK),
    "not_found": ("not_found", EXIT_NOT_FOUND),
    "http": ("upstream_error", EXIT_ERROR),
    "unsupported": ("upstream_error", EXIT_ERROR),
}


class ScannerError(Exception):
    """An error with a stable machine-readable code and an exit code."""

    def __init__(
        self,
        code: str,
        message: str,
        hint: str | None = None,
        exit_code: int = EXIT_ERROR,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.hint = hint
        self.exit_code = exit_code

    def to_dict(self) -> dict[str, Any]:
        error: dict[str, Any] = {"code": self.code, "message": self.message}
        if self.hint:
            error["hint"] = self.hint
        return {"error": error}
