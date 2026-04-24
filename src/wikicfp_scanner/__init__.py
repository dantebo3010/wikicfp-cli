"""WikiCFP Scanner — AI-powered CLI to find the perfect academic conferences."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("wikicfp-scanner")
except PackageNotFoundError:
    __version__ = "unknown"
