"""WikiCFP Scanner: find and rank upcoming WikiCFP conferences for a research paper."""

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("wikicfp-scanner")
except PackageNotFoundError:
    __version__ = "unknown"
