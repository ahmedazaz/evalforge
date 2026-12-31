# Contributing

## Workflow

1. Choose an issue from the current milestone. Phases are completed in order.
2. Create a branch from `main`: `feat/`, `fix/`, `docs/`, `test/` or `chore/` followed by
   a short name, such as `feat/jsonl-validation`.
3. Make the change with its tests and documentation.
4. Open a pull request that links the issue, for example `Closes #9`.
5. Merge after review and, from Phase 2, passing CI.

## Commit messages

Use `type: summary`, with one of the branch types above as the type:

```text
feat: report line numbers for invalid dataset rows
```

## Definition of done

- Acceptance criteria are met
- Important behaviour has tests, and they pass
- Documentation and `CHANGELOG.md` match the change
- The pull request shows how the result was verified

Record important technical choices in [docs/DECISIONS.md](docs/DECISIONS.md), and add an
entry to the [development log](docs/DEVELOPMENT_LOG.md) when a phase is completed.

Never commit secrets or private datasets.

## Development setup

Follow the [quick start](README.md#development-quick-start), then run these checks before
opening a pull request:

```bash
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest
```

- `uv run pytest -m "not integration"` runs only the tests that need no database.
- Integration tests create and delete their own temporary database.
- After changing `storage/tables.py`, run
  `uv run alembic revision --autogenerate -m "summary"` and review the generated file.
- `docker compose down` stops PostgreSQL and keeps its data.
- If port 5432 is already in use, stop the other service or change the port in both
  `compose.yaml` and `.env`.
