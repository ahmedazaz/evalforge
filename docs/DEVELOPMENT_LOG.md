# Development Log

Newest entry first.

## 2026-12-31: First real application, ai-recruiter-assistant (in review)

- Added datasets built from the application's labels: 760 development and 1,140 test cases.
- Added a small adapter that reads stored verdicts through the application's API. The
  application itself is unchanged.
- Verified locally: Ruff, mypy, 117 unit tests and 22 integration tests pass. The datasets match
  the original labels in an independent check.
- Ran against the real application. The test CVs gave 88.8% (1,012 of 1,140) with no errors, the
  same as the application's own evaluation.
- The development CVs gave 87.6% instead of the published 88.6%. Kappa, precision and recall
  closely match the rejected prompt `match-v2`, so its results are most likely the stored ones.

## 2026-12-30: Phase 4, Evaluation Engine (in review)

- Added targets, deterministic metrics, the engine, summaries and `evalforge run`.
- Added `dataset_file`, so that CI does not need a database (ADR-013).
- The demo scores 100% for the good version and 60% for the degraded one, as designed.
- Started before CI ran on GitHub, with approval. Not merged until CI passes.
- Verified locally: Ruff, mypy, 112 unit tests and 22 integration tests pass. Eight
  deliberate mistakes in the code are each caught by a test, after three tests were
  strengthened.
- Not included: saving runs (Phase 5), and evaluating one of our real applications.

## 2026-12-30: Phase 3, Dataset Management (in review)

- Added dataset validation, immutable versions, migrations and CLI commands.
- Removed the planned dataset description, because nothing uses it yet.
- Started before Phase 2 finished, with approval, because GitHub had not started the CI
  jobs. Nothing from this phase is merged until CI passes.
- Verified locally: Ruff, mypy, 36 unit tests and 21 PostgreSQL integration tests pass.
- A review with difficult inputs found that very long case IDs failed in the database with
  a misleading message. IDs are now limited to 200 characters.

## 2026-12-30: Phase 2, Project Setup (in progress)

- Added the Python project, settings, local PostgreSQL and the first tests.
- Verified locally: Ruff, mypy, 6 unit tests and 1 PostgreSQL integration test pass.
- Remaining: continuous integration (P2-3).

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
