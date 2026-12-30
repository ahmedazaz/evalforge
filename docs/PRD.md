# Product Requirements

## Problem

A change to a prompt, model or retrieval setting can make an AI application worse
without causing any error. Checking a few answers by hand does not reveal this
reliably. EvalForge makes the check repeatable: same questions, same scoring,
recorded evidence, clear verdict.

## Users and use cases

The primary user is a developer who maintains an LLM, RAG or agent application.

| ID | Use case |
|---|---|
| UC-1 | Keep a versioned set of test questions |
| UC-2 | Run an application against it and see the scores |
| UC-3 | Look up an earlier run and the exact settings it used |
| UC-4 | Compare a new version with an approved baseline |
| UC-5 | See which cases became worse, and why |
| UC-6 | Block a pull request that lowers quality |

## Functional requirements

| ID | Requirement | Use case | Issues |
|---|---|---|---|
| FR-1 | Import a JSONL dataset; on failure, report every error with its line and field, and store nothing | UC-1 | P3-1, P3-2 |
| FR-2 | Create a new immutable version for new content; return the existing version for identical content | UC-1 | P3-2, P3-3 |
| FR-3 | Evaluate an application over HTTP or as a Python callable | UC-2 | P4-1 |
| FR-4 | Score cases with exact match, keyword/rule and JSON Schema metrics, and measure latency and errors | UC-2 | P4-2 to P4-5 |
| FR-5 | Finish the run when individual cases fail | UC-2 | P4-3 |
| FR-6 | Store the dataset version, application and prompt version, configuration, timestamps, case results and aggregates of each run | UC-3 | P5-1, P5-2 |
| FR-7 | Export a run to JSON and import it without data loss | UC-3, UC-6 | P5-3 |
| FR-8 | Compare two compatible runs and list newly failing and newly passing cases; refuse incompatible runs | UC-4, UC-5 | P6-1 |
| FR-9 | Apply configured thresholds and return a pass or regression verdict | UC-4, UC-6 | P6-2, P9-2 |
| FR-10 | Set a run as the baseline for an application and dataset | UC-4 | P6-3 |
| FR-11 | Produce Markdown and JSON reports | UC-5, UC-6 | P6-4 |
| FR-12 | Offer datasets, runs, comparisons and baselines over a REST API | UC-1 to UC-5 | P7-1 to P7-3 |
| FR-13 | Show runs, comparisons and failed cases in a dashboard | UC-3, UC-5 | P8-1, P8-2 |

## Quality requirements

| ID | Requirement |
|---|---|
| NFR-1 | Scoring and comparing the same stored outputs always gives the same result for deterministic metrics |
| NFR-2 | Secret values are never written to the database, exports, reports or logs |
| NFR-3 | Automated tests need no paid API and no external network service |
| NFR-4 | A new metric or target can be added without changing the engine |
| NFR-5 | The full system starts locally with one Docker Compose command |

## Non-goals for the MVP

- LLM-as-a-Judge, faithfulness, answer relevance and context relevance (Phase 11)
- Agent trajectory evaluation
- Model training or hosting, and production monitoring
- User accounts, permissions and billing
- Distributed execution

The MVP has no authentication. Run it locally or on a private network only.

## The MVP is successful when

1. A new user completes the quick start from a clean clone.
2. A deliberately degraded demo application fails the CI gate, and a good one passes.
3. The report identifies the cases that caused the failure.
