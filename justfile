# Task runner. `just --list` for recipes.

default:
    @just --list

# needs a C compiler (tree-sitter-r is built from its git tag)
sync:
    uv sync --all-extras

# the lint, type and test commands of .github/workflows/ci.yml; R tests are skipped without R
check: sync
    uv run ruff check .
    uv run ruff format --check .
    uv run mypy
    uv run pytest
