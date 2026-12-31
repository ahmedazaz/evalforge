# Decisions

Each entry records an important choice. To change one, add a new entry that replaces it;
do not rewrite history. ADR-001 to ADR-012 were accepted on 2026-12-30.

## ADR-001: Use a modular monolith

- **Context:** The system has one team, one database and a small workload.
- **Decision:** Build one Python package with enforced module boundaries.
- **Alternatives:** Microservices would allow independent scaling, but add network failures and deployment work.
- **Consequences:** Simple to run and test. Boundaries depend on discipline and review.

## ADR-002: Use Python 3.13 with uv

- **Context:** FastAPI, SQLAlchemy and Streamlit require Python 3.11 or later.
- **Decision:** Use Python 3.13, with uv managing Python, dependencies and the lock file.
- **Alternatives:** pip with venv has no lock file by default. Poetry offers little extra here.
- **Consequences:** Environments are reproducible. Contributors must install uv.

## ADR-003: Use FastAPI and Pydantic

- **Context:** The API, files and engine all need validated, typed data.
- **Decision:** Use Pydantic models throughout and FastAPI for HTTP.
- **Alternatives:** Django includes much we do not need. Flask needs separate validation.
- **Consequences:** One set of types also produces the API documentation.

## ADR-004: Use PostgreSQL with SQLAlchemy and Alembic

- **Context:** Runs, cases and scores are relational, while outputs and settings vary in shape.
- **Decision:** Use PostgreSQL with JSONB for variable data, SQLAlchemy for access and Alembic for migrations.
- **Alternatives:** SQLite is simpler but weaker for concurrent writes. MongoDB suits mostly non-relational data.
- **Consequences:** Strong constraints. Integration tests need a real PostgreSQL.

## ADR-005: Add a command-line interface

- **Context:** CI needs a command with exit codes, and users need the tool before the API exists.
- **Decision:** Add a CLI built with Typer.
- **Alternatives:** argparse avoids a dependency but needs more code. API only would force CI to run a server.
- **Consequences:** The CLI and API must share services so their results agree.

## ADR-006: Do not use MLflow in the MVP

- **Context:** The brief asks us to assess MLflow for experiment tracking. Regression detection needs structured results for every case.
- **Decision:** Store runs in PostgreSQL only.
- **Alternatives:** MLflow as the main store would tie comparison to its data model. Using both creates two sources of truth.
- **Consequences:** We build our own run views. An optional MLflow exporter can be added if users need it.

## ADR-007: Do not use RAGAS in the MVP

- **Context:** RAGAS provides RAG metrics, which are planned for Phase 11.
- **Decision:** Start with our own deterministic metrics. Later, compare RAGAS with custom versions behind the `Metric` interface.
- **Alternatives:** Adding it now brings many dependencies before they are used.
- **Consequences:** The MVP has no semantic metrics.

## ADR-008: Run evaluations without a task queue

- **Context:** Evaluations started through the API outlast a request.
- **Decision:** Run them in the API process and keep their status in PostgreSQL.
- **Alternatives:** Celery with Redis survives restarts and scales out, but adds two components.
- **Consequences:** A restart interrupts active runs, which are then marked failed. Revisit if several workers are needed.

## ADR-009: Keep CI baselines in JSON files

- **Context:** CI machines are temporary and cannot reach a developer's database.
- **Decision:** Export runs to versioned JSON and let comparison accept files.
- **Alternatives:** A shared database needs hosting and credentials. CI artifacts expire.
- **Consequences:** Baseline changes are reviewable. Files may expose private data or grow large.

## ADR-010: Count application errors as failures

- **Context:** Cases without a response could be excluded from quality scores.
- **Decision:** Score them as 0 and failed. Record evaluator errors separately and never let them pass the gate.
- **Alternatives:** Excluding them would make an application that crashes on hard cases look better.
- **Consequences:** One outage affects both quality and error rate, so reports must show both.

## ADR-011: Use TOML for run configuration

- **Context:** Run settings must be readable, reviewable and support comments.
- **Decision:** Use TOML, read with Python's standard library.
- **Alternatives:** YAML needs a dependency and has surprising type conversions. JSON has no comments.
- **Consequences:** Deeply nested settings are less convenient, so the format should stay flat.

## ADR-012: Build the dashboard with Streamlit over the API

- **Context:** The MVP needs a useful interface without a second toolchain.
- **Decision:** Use Streamlit and let it read data only through the API.
- **Alternatives:** React gives more control but adds a language and build system. Direct database access would duplicate logic.
- **Consequences:** Fast to build, with limited control over interaction.

## ADR-013: Let runs read a dataset file

- **Status:** Proposed with Phase 4.
- **Context:** CI has no permanent database, but a run could only name a stored dataset.
- **Decision:** Accept either `dataset` (stored) or `dataset_file` (JSONL). Both record the
  content hash.
- **Alternatives:** Importing the dataset into a temporary database on every CI run works, but
  is slower and needs more setup.
- **Consequences:** CI and quick trials need no database. Runs from a file have no version
  number, so comparison relies on the content hash, as already planned.
