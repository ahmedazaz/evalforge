# Development Log

Newest entry first.

## 2026-12-30: Phase 3, Dataset Management (in review)

- Added dataset validation, immutable versions, migrations and CLI commands.
- Removed the planned dataset description, because nothing uses it yet.
- Started before Phase 2 finished, with approval, because GitHub had not started the CI
  jobs. Nothing from this phase is merged until CI passes.
- Verified locally: Ruff, mypy, 36 unit tests and 21 PostgreSQL integration tests pass.
- A review with difficult inputs found that very long case IDs failed in the database with
  a misleading message. IDs are now limited to 200 characters.

## 2026-12-30: Phase 2, Project Setup

- Added the Python project, settings, local PostgreSQL and the first tests.
- Verified locally: Ruff, mypy, 6 unit tests and 1 PostgreSQL integration test pass.
- Added continuous integration on 2026-12-31: Ruff, mypy and pytest with PostgreSQL run on
  every pull request and on `main`.
- Verified on GitHub: the pipeline passes on the clean branch and on `main`, and fails in
  both jobs when a test is deliberately broken (PR #38, closed without merging).

## 2026-12-30: Phase 1, Requirements & Architecture

- Wrote the PRD, architecture, decisions and contributor documents.
- Split the Phase 0 plan into these documents and removed the original file.
- Refined the plan: run configuration uses TOML, and evaluator errors can never pass
  the gate.
- Verified: JSON and TOML examples parse, internal links resolve, and every roadmap
  issue in Phases 3 to 9 that adds a product feature maps to a requirement.
- Remaining: Phase 2, Project Setup. No application code exists yet.

## 2026-12-30: Phase 0, Inspection & Planning

- Confirmed a greenfield start and agreed the scope, architecture and roadmap.
- Created the repository, 12 milestones and 34 issues.
