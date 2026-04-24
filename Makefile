.PHONY: install test lint typecheck format docs clean build

install:
	uv sync --all-extras

test:
	uv run pytest

lint:
	uv run ruff check .

typecheck:
	uv run mypy src/wikicfp_scanner

format:
	uv run ruff format .

docs:
	cd documentation && mkdocs serve

clean:
	rm -rf dist/ htmlcov/ .pytest_cache/ .mypy_cache/

build:
	uv build
