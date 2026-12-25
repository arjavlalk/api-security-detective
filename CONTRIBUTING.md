# Contributing to API Security Detective

We welcome contributions that improve rule accuracy, safety guardrails, documentation, and test coverage.

## Development Workflow

1. Fork and create a feature branch.
2. Run Python checks:
   ```bash
   uv run ruff check .
   uv run ruff format --check .
   uv run mypy packages/asd-core/src packages/asd-cli/src apps/api/src apps/worker/src
   uv run pytest -v
   ```
3. Run Frontend checks in `apps/web`:
   ```bash
   npm run typecheck
   npm run lint
   npm run build
   ```
4. Include positive, negative, and edge-case fixtures for any new detection rule.
