# EvalForge: Phase 0 Plan

Status: **approved**. Date: 2026-12-30.
Milestones and issues are in [ROADMAP.md](ROADMAP.md).
In Phase 1 this document is split into `PRD.md`, `ARCHITECTURE.md` and `DECISIONS.md`.

## 1. Inspection results

| Checked | Result | Consequence |
|---|---|---|
| Existing code | None | Greenfield start |
| Python | FastAPI, SQLAlchemy and Streamlit now need 3.11+ | Use Python 3.13, installed by `uv` |
| PyPI name `evalforge` | Taken by another LLM evaluation tool | Fine for a repository name; publishing a package would need another name |

## 2. Project overview

AI applications change behaviour when a prompt, model or retrieval setting
changes, often without any error. EvalForge runs an application against a fixed
dataset, scores each answer, stores the evidence, and reports whether a new
version is worse than the old one.

The core workflow is:

```text
dataset version -> run application -> score cases -> save run -> compare with baseline -> pass / fail
```

**Primary user:** a developer who maintains an LLM, RAG or agent application and
wants to know whether a change is safe to merge.

## 3. Scope and boundaries

**In the MVP**

- Versioned JSONL datasets
- Applications connected over HTTP or as a Python callable
- Deterministic metrics, latency and error rate
- Stored runs, run comparison and regression thresholds
- Markdown and JSON reports, a REST API, a Streamlit dashboard, a CI gate

**After the MVP**

- LLM-as-a-Judge, faithfulness, answer relevance and context relevance
- Optional RAGAS adapter
- Agent trajectory evaluation, such as tool-call checks

**Out of scope**

- Training or hosting models
- Production traffic monitoring
- Multi-tenant accounts and billing
- Distributed execution

The MVP has no authentication, so it must run locally or on a private network.

## 4. Proposed architecture

A **modular monolith**: one Python package with clear internal boundaries.

```text
   CLI (local, CI)         Streamlit dashboard
        |                          | HTTP
        |                       FastAPI
        +------------+-------------+
                     |
              Services (use cases)
                     |
   +---------+-------+-----+------------+-----------+
   |         |             |            |           |
datasets   targets       engine     regression   reporting
          (HTTP, Python)    |
                         metrics
                     |
             storage (repositories)
                     |
                 PostgreSQL
```

**Dependency rule:** `engine`, `metrics` and `regression` never import the
database, FastAPI or Streamlit. They take plain Pydantic objects and return plain
Pydantic objects, so they can be unit tested without infrastructure and reused by
both the CLI and the API.

### Extension points

| Interface | Responsibility | First implementations |
|---|---|---|
| `Target` | Send one test case to the application and return its response | HTTP, Python callable |
| `Metric` | Score one response | exact match, keyword/rule, JSON Schema |

A target returns `output`, plus optional `contexts` (needed later for RAG metrics)
and `metadata`. EvalForge measures latency and captures errors itself.

Each metric declares a `kind`: `deterministic` or `llm_judge`. The kind is stored
with every score and shown in reports, so the two are never mixed silently.

### Data model

| Table | Holds |
|---|---|
| `datasets` | Name and description |
| `dataset_versions` | Immutable version number and SHA-256 content hash |
| `test_cases` | Input, expected output, metadata |
| `runs` | Dataset version, application and prompt version, config snapshot, status, timestamps, aggregates |
| `case_results` | Output, contexts, latency, error for each case |
| `metric_scores` | Metric name, version, kind, score, pass/fail, reason |
| `baselines` | The approved run for an application and dataset (Phase 6) |

### Rules that keep results trustworthy

1. **Datasets are immutable.** Changed content creates a new version. Otherwise
   two runs could look comparable while testing different questions.
2. **Application errors count as failed cases.** Excluding them would make an
   application that crashes on hard questions look better.
3. **Evaluator errors are recorded separately.** A judge timeout is not the
   application's fault. Reports show how many cases were actually scored.
4. **Comparison requires the same dataset version and metric configuration.**
   Otherwise EvalForge refuses instead of giving a misleading answer.
5. **Averages are not enough.** Comparisons also list the cases that changed from
   pass to fail.

### Regression policy

- Quality metrics: maximum allowed drop, plus an optional minimum value
- Error rate: maximum allowed increase
- Latency: maximum allowed percentage increase at p95
- CLI exit codes: `0` passed, `1` regression, `2` invalid input or execution error

Small datasets are noisy: in a 20-case dataset, one case moves the pass rate by
5 points. Reports therefore always show the case count. Statistical tests are a
later improvement.

### CI without a permanent database

CI machines are temporary and cannot see a developer's database. Runs can therefore
be exported to JSON, and the comparison works on two run files as well as stored
runs. A repository can keep its approved baseline file under version control.

### Security

- Secrets are referenced by environment variable name and never stored in a run.
- Python callable targets are CLI-only, because exposing them through the API would
  allow remote code execution.
- HTTP targets started through the API are limited to an allowlist, to prevent
  requests to internal services (SSRF).

## 5. Technology decisions

| Decision | Why | Alternatives considered |
|---|---|---|
| **Modular monolith** | One deployable unit with testable boundaries | Microservices: network and deployment cost with no benefit at this size |
| **Python 3.13, managed by uv** | Works with the chosen libraries; uv handles both Python and a lock file | pip + venv: no lock file by default. Poetry: does not add enough over uv |
| **FastAPI + Pydantic** | Same typed models for validation and API docs | Django: more framework than needed. Flask: validation must be added |
| **PostgreSQL** | Relations and constraints for runs, JSONB for flexible config | SQLite: simpler, but weaker for concurrent writes. MongoDB: the data is mostly relational |
| **SQLAlchemy + Alembic** | Mature database access and repeatable schema changes | Raw SQL: more mapping code. SQLModel: another layer over SQLAlchemy |
| **Typer CLI (added to your stack)** | The CI gate needs a command with exit codes; also useful before the API exists | argparse: no dependency, but more code. API only: CI would need a running server |
| **httpx** | Async calls with timeouts, for bounded concurrency | requests: no async support |
| **Streamlit, through the API** | Fast to build; going through HTTP keeps one source of business logic | React/Next.js: a second language and toolchain. Direct database access: duplicates logic |
| **No task queue in the MVP** | API runs execute in-process, with status stored in PostgreSQL | Celery/Redis: worthwhile only with multiple workers. Trade-off: a restart interrupts a run, which is then marked failed |
| **No MLflow in the MVP** | Our tables must hold per-case evidence for comparison anyway, so MLflow would be a second source of truth and adds about 20 direct dependencies | MLflow as the main store, or as an optional exporter later |
| **No RAGAS in the MVP** | It serves the later RAG metrics and brings about 20 direct dependencies | Add behind the `Metric` interface as an optional extra |
| **Ruff, mypy, pytest** | Formatting, linting, types and tests with few tools | Black + isort + Flake8: three tools for what Ruff does |

## 6. Initial folder structure

Folders are created in the phase that needs them, not all at once.

```text
evalforge/
├── .github/
│   ├── ISSUE_TEMPLATE/
│   ├── pull_request_template.md
│   └── workflows/ci.yml        # Phase 2
├── docs/
│   ├── PRD.md
│   ├── ARCHITECTURE.md
│   ├── ROADMAP.md
│   ├── DECISIONS.md
│   └── DEVELOPMENT_LOG.md
├── src/evalforge/
│   ├── models.py               # shared Pydantic models
│   ├── config.py               # Phase 2
│   ├── cli.py                  # Phase 2
│   ├── datasets/               # Phase 3
│   ├── storage/                # Phase 3
│   ├── services/               # Phase 3
│   ├── targets/                # Phase 4
│   ├── metrics/                # Phase 4
│   ├── engine/                 # Phase 4
│   ├── regression/             # Phase 6
│   ├── reporting/              # Phase 6
│   └── api/                    # Phase 7
├── dashboard/                  # Phase 8
├── migrations/                 # Phase 3
├── examples/                   # sample dataset and demo application
├── tests/
│   ├── unit/
│   └── integration/
├── compose.yaml                # PostgreSQL in Phase 2, full stack in Phase 10
├── Dockerfile                  # Phase 10
├── pyproject.toml
├── uv.lock
├── README.md
├── CONTRIBUTING.md
└── CHANGELOG.md
```

## 7. Adjustments to the original brief

| Brief | Proposal | Reason |
|---|---|---|
| Application integration has no phase | Phase 4, before the engine | The engine needs something to call |
| Reporting has no phase | Phase 6 | A report presents a comparison |
| GitHub Actions in Phase 9 | Basic CI in Phase 2; Phase 9 adds the regression gate | Every pull request should be tested from the start |
| Advanced metrics have no phase | Phase 11, after the MVP | Judges need calibration and cost control, and depend on a working engine |

## 8. Main risks

| Risk | Response |
|---|---|
| Model output varies between runs | Show changed cases and case counts; repeated runs are a later option |
| LLM judges are inconsistent or biased | Keep them separate, version their prompts, check them against human labels |
| Scope grows beyond a portfolio project | One phase at a time, each with acceptance criteria |
| Provider cost and flaky tests | Tests and the demo use a fake application, with no paid API calls |
