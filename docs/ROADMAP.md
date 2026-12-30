# EvalForge Roadmap

Status: **approved** on 2026-12-30. Progress is tracked in GitHub milestones and issues.
Each phase is one GitHub milestone. A phase starts only when the previous one is
tested, documented and approved.

**Definition of done for every issue:** acceptance criteria met, tests passing in CI
(from Phase 2), documentation and changelog updated, verification results in the
pull request.

**Labels:** `type:feature`, `type:docs`, `type:infra`, `type:test`, `type:bug`,
plus one `phase:N` label.

| Milestone | Outcome | Depends on |
|---|---|---|
| Phase 0: Inspection & Planning | Approved plan | - |
| Phase 1: Requirements & Architecture | Agreed PRD, architecture and decisions | 0 |
| Phase 2: Project Setup | Tested, linted empty project with CI | 1 |
| Phase 3: Dataset Management | Validated, versioned datasets | 2 |
| Phase 4: Evaluation Engine | Score an application from the CLI | 3 |
| Phase 5: Experiment Tracking | Saved and retrievable runs | 4 |
| Phase 6: Regression Detection | Compare runs and produce reports | 5 |
| Phase 7: API | The same workflow over HTTP | 6 |
| Phase 8: Dashboard | Visual comparison and failed cases | 7 |
| Phase 9: Testing & CI/CD | Pipeline fails on regression | 6 (full test: 8) |
| Phase 10: Docker & Documentation | One-command demo, MVP release | 9 |
| Phase 11: Advanced Evaluation (post-MVP) | RAG metrics and LLM judges | 10 |

IDs such as `P3-2` are planning IDs; GitHub assigns its own issue numbers.

## Phase 0: Inspection & Planning

**P0-1 Approve the plan and create the repository** (`type:docs`)
- [ ] Architecture and roadmap approved
- [ ] Repository created with labels, milestones and the approved issues
- [ ] Planning documents committed

## Phase 1: Requirements & Architecture

**P1-1 Write the PRD** (`type:docs`)
- [ ] Defines users, use cases, MVP scope and non-goals
- [ ] Every MVP feature has testable requirements

**P1-2 Document the architecture** (`type:docs`)
- [ ] Module boundaries, data flow and database schema are described
- [ ] `Target` and `Metric` contracts are specified with examples
- [ ] JSONL dataset format is specified with valid and invalid examples

**P1-3 Record the initial decisions** (`type:docs`)
- [ ] Each decision states context, choice, alternatives and consequences
- [ ] Covers the MLflow, RAGAS, task queue and CI baseline decisions

**P1-4 Add the repository documents** (`type:docs`)
- [ ] README, CONTRIBUTING, CHANGELOG and DEVELOPMENT_LOG exist
- [ ] Branch, commit and pull request conventions are documented
- [ ] Issue and pull request templates exist

## Phase 2: Project Setup

**P2-1 Create the Python project** (`type:infra`)
- [ ] `uv sync` creates a working environment from the lock file
- [ ] `evalforge --version` works
- [ ] Ruff, mypy and pytest pass

**P2-2 Add configuration and local PostgreSQL** (`type:infra`)
- [ ] `docker compose up -d` starts a healthy PostgreSQL
- [ ] Settings come from environment variables; missing values give a clear error
- [ ] `.env.example` exists and `.env` is ignored by git

**P2-3 Add continuous integration** (`type:infra`)
- [ ] Lint, type check and tests run on every pull request
- [ ] CI provides PostgreSQL for integration tests
- [ ] A deliberately failing test is shown to fail the pipeline

## Phase 3: Dataset Management

**P3-1 Parse and validate JSONL datasets** (`type:feature`)
- [ ] Valid files produce typed test cases
- [ ] Errors report the line number and field, and all errors are listed together
- [ ] Empty files, duplicate case IDs and invalid UTF-8 are rejected

**P3-2 Store immutable dataset versions** (`type:feature`)
- [ ] Migrations apply to and roll back from an empty database
- [ ] New content creates a new version; identical content returns the existing one
- [ ] A failed import leaves no partial data

**P3-3 Add dataset CLI commands** (`type:feature`)
- [ ] `dataset import`, `dataset list` and `dataset show` work
- [ ] Invalid input exits with code 2
- [ ] A sample dataset and usage guide are included

## Phase 4: Evaluation Engine

**P4-1 Connect applications through targets** (`type:feature`)
- [ ] HTTP and Python callable targets follow the same contract
- [ ] Timeouts, HTTP errors and malformed responses become recorded errors
- [ ] A fake application is available for tests and demos

**P4-2 Implement deterministic metrics** (`type:feature`)
- [ ] Exact match, keyword/rule and JSON Schema metrics work
- [ ] Each score has a name, version, kind, value, pass/fail and reason
- [ ] A new metric can be added without changing the engine

**P4-3 Execute evaluations** (`type:feature`)
- [ ] Cases run with configurable, bounded concurrency
- [ ] One failing case does not stop the run
- [ ] Result order is stable

**P4-4 Calculate aggregates** (`type:feature`)
- [ ] Mean score, pass rate, error rate and p50/p95 latency are reported
- [ ] Application errors count as failures; evaluator errors are separate
- [ ] Results match hand-calculated examples

**P4-5 Run evaluations from a config file** (`type:feature`)
- [ ] `evalforge run --config <file>` prints a summary
- [ ] Unknown metrics and invalid settings are rejected before any case runs

## Phase 5: Experiment Tracking

**P5-1 Save evaluation runs** (`type:feature`)
- [ ] All fields required by the brief are stored
- [ ] Secrets are never written to the database, proven by a test
- [ ] Failed or interrupted runs have a clear status

**P5-2 Retrieve and filter runs** (`type:feature`)
- [ ] Runs can be listed by dataset, application and date
- [ ] One run shows its configuration, aggregates and case results

**P5-3 Export and import runs as JSON** (`type:feature`)
- [ ] An exported run reloads without losing data
- [ ] The file has a schema version; unsupported versions are rejected

## Phase 6: Regression Detection

**P6-1 Compare two runs** (`type:feature`)
- [ ] Shows metric changes and cases that newly fail or newly pass
- [ ] Refuses different dataset versions or metric configurations
- [ ] Works with stored runs and exported files

**P6-2 Apply regression thresholds** (`type:feature`)
- [ ] Supports maximum drop, minimum value and percentage increase
- [ ] Values exactly on a threshold are tested
- [ ] Exit codes are 0, 1 and 2 as documented

**P6-3 Manage baselines** (`type:feature`)
- [ ] A completed run can be set as the baseline for an application and dataset
- [ ] A missing baseline gives a clear error, never a silent pass

**P6-4 Generate reports** (`type:feature`)
- [ ] Markdown and JSON reports include verdict, metrics and failed cases
- [ ] Reports show case counts and label each metric's kind

## Phase 7: API

**P7-1 Add dataset and run read endpoints** (`type:feature`)
- [ ] Dataset upload, dataset listing and run retrieval work
- [ ] Lists are paginated, uploads have a size limit, errors share one format

**P7-2 Start evaluations through the API** (`type:feature`)
- [ ] The request returns a run ID immediately and status can be polled
- [ ] Runs interrupted by a restart are marked failed
- [ ] Python targets are unavailable and HTTP targets use an allowlist

**P7-3 Add comparison and baseline endpoints** (`type:feature`)
- [ ] The API and CLI give the same verdict for the same runs
- [ ] OpenAPI docs include examples

## Phase 8: Dashboard

**P8-1 Show runs and metrics** (`type:feature`)
- [ ] Runs can be filtered and opened
- [ ] Empty, loading and API error states are handled

**P8-2 Show comparisons and failed cases** (`type:feature`)
- [ ] Two runs can be compared with regressions highlighted
- [ ] A failed case shows input, expected output, actual output and reason
- [ ] The dashboard uses only the API

## Phase 9: Testing & CI/CD

**P9-1 Add an end-to-end test** (`type:test`)
- [ ] Covers import, run, save, compare and report using the fake application
- [ ] Coverage is reported and gaps in core modules are reviewed

**P9-2 Add the CI regression gate** (`type:infra`)
- [ ] An example workflow compares a run with a committed baseline
- [ ] A good version passes and a deliberately degraded version fails
- [ ] The report appears in the workflow summary

## Phase 10: Docker & Documentation

**P10-1 Containerize the full application** (`type:infra`)
- [ ] One command starts PostgreSQL, API and dashboard
- [ ] Containers run as non-root and have health checks
- [ ] Migrations run in a defined step

**P10-2 Complete the documentation and release the MVP** (`type:docs`)
- [ ] A new user can finish the quick start from a clean clone
- [ ] README includes the problem, architecture, screenshots and limitations
- [ ] Version 0.1.0 is tagged with release notes

## Phase 11: Advanced Evaluation (post-MVP)

**P11-1 Add an LLM-as-a-Judge metric** (`type:feature`)
- [ ] Judge model and prompt version are recorded
- [ ] Cost and evaluator errors are reported
- [ ] Agreement with a small human-labelled set is measured

**P11-2 Add RAG metrics** (`type:feature`)
- [ ] Faithfulness, answer relevance and context relevance are available
- [ ] RAGAS and custom implementations are compared before choosing
- [ ] Any new dependency is an optional extra
