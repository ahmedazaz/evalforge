# EvalForge

Find out whether a change to your AI application made it better or worse, before you
ship it.

EvalForge will run an LLM, RAG or agent application against a fixed dataset, score the
answers, record the run and compare it with an approved baseline. When quality falls
below your thresholds, it can fail the CI pipeline.

> **Status: early development.** EvalForge can evaluate an application and print the
> scores. Saving and comparing runs is not available yet. Progress is tracked in
> [milestones](https://github.com/ahmedazaz/evalforge/milestones).

## How it will work

```text
dataset version -> run application -> score cases -> save run -> compare with baseline -> pass / fail
```

## Planned for the MVP

- Versioned JSONL datasets
- HTTP and Python application targets
- Exact match, keyword/rule and JSON Schema metrics, plus latency and error rate
- Stored runs, regression thresholds and reports
- CLI, REST API, dashboard and CI gate

LLM-as-a-Judge and RAG metrics follow after the MVP.

## Development quick start

Requires [uv](https://docs.astral.sh/uv/) and Docker.

```bash
uv sync
cp .env.example .env
docker compose up -d --wait
uv run alembic upgrade head
uv run pytest
```

Evaluate the two versions of the demo application. This needs no database:

```bash
uv run evalforge run --config examples/support-bot/good.toml
uv run evalforge run --config examples/support-bot/degraded.toml
```

Store a dataset:

```bash
uv run evalforge dataset import support-questions examples/support-questions.jsonl
uv run evalforge dataset show support-questions
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for all checks.

## Documentation

- [Evaluation guide](docs/EVALUATION.md)
- [Dataset guide](docs/DATASETS.md)
- [Product requirements](docs/PRD.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Decisions](docs/DECISIONS.md)
- [Roadmap](docs/ROADMAP.md)
- [Development log](docs/DEVELOPMENT_LOG.md)
- [Contributing](CONTRIBUTING.md)
- [Changelog](CHANGELOG.md)
