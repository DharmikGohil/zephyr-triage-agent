.PHONY: install dev mcp test lint typecheck boundaries eval check
export PYTHONPATH = src

install:
	uv sync

dev:
	uv run uvicorn bootstrap.server:app --app-dir src --reload --port 8000

mcp:
	uv run python -m bootstrap.mcp_server

test:
	uv run pytest

lint:
	uv run ruff format --check src tests scripts
	uv run ruff check src tests scripts

typecheck:
	uv run mypy src

boundaries:
	cd src && uv run lint-imports --config ../pyproject.toml

eval:
	uv run python -m scripts.evaluate --check ../docs/benchmarks/triage_test.json

check: lint typecheck boundaries test eval
