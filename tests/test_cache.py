"""Tests for file cache."""

from wikicfp_scanner.cache.file_cache import FileCache
from wikicfp_scanner.config import CacheConfig


class TestFileCache:
    def test_get_set(self, tmp_path) -> None:
        config = CacheConfig(cache_dir=tmp_path)
        cache = FileCache(config)
        cache.set("https://example.com", "content", "default")
        assert cache.get("https://example.com", "default") == "content"
        cache.close()

    def test_get_missing(self, tmp_path) -> None:
        config = CacheConfig(cache_dir=tmp_path)
        cache = FileCache(config)
        assert cache.get("https://missing.com", "default") is None
        cache.close()

    def test_clear(self, tmp_path) -> None:
        config = CacheConfig(cache_dir=tmp_path)
        cache = FileCache(config)
        cache.set("https://example.com", "content", "default")
        cache.clear()
        assert cache.get("https://example.com", "default") is None
        cache.close()

    def test_json_get_set(self, tmp_path) -> None:
        config = CacheConfig(cache_dir=tmp_path)
        cache = FileCache(config)
        cache.set_json("key", {"data": "value"}, "default")
        result = cache.get_json("key", "default")
        assert result == {"data": "value"}
        cache.close()
