# Architecture

This describes the agreed design. Modules are added in the phase shown in the
[roadmap](ROADMAP.md); see the [development log](DEVELOPMENT_LOG.md) for what exists now.
Reasons and alternatives are in [DECISIONS.md](DECISIONS.md).

## Overview

EvalForge is a modular monolith: one Python package with clear internal boundaries.

```text
   CLI (local, CI)         Streamlit dashboard
        |                          | HTTP
        |                       FastAPI
        +------------+-------------+
                     |
              services (use cases)
                     |
   +---------+-------+-----+------------+-----------+
   |         |             |            |           |
datasets   targets       engine     regression   reporting
                            |
                         metrics
                     |
             storage (repositories)
                     |
                 PostgreSQL
```

| Module | Responsibility |
|---|---|
| `models` | Pydantic types shared by all modules |
| `datasets` | Parse and validate JSONL, calculate the content hash |
| `targets` | Call the application being evaluated |
| `metrics` | Score one response |
| `engine` | Run cases, collect scores, calculate aggregates |
| `regression` | Compare two runs and apply thresholds |
| `reporting` | Turn a run or comparison into Markdown or JSON |
| `storage` | Save and load data in PostgreSQL |
| `services` | Combine modules into use cases for the CLI and API |

**Dependency rule:** `datasets`, `metrics`, `engine`, `regression` and `reporting`
do not import `storage`, FastAPI or Streamlit. They exchange `models` objects, so they
can be tested without infrastructure.

## Data flow of a run

1. Load the run configuration and dataset version.
2. Validate everything that can fail early: metric names, metric settings, and
   whether each case has the data its metrics need.
3. Send cases to the target with bounded concurrency; record output, latency or error.
4. Score each response with every configured metric.
5. Calculate aggregates.
6. Save the run, export it, or both.

## Dataset format

UTF-8 JSONL: one JSON object per line. Blank lines are ignored.

| Field | Type | Required | Meaning |
|---|---|---|---|
| `id` | string, 1 to 200 characters | yes | Unique within the file; matches cases between runs |
| `input` | string or object | yes | Sent to the application |
| `expected_output` | any JSON value | no | Reference answer; required by exact match |
| `metadata` | object | no | Tags or per-case data |

Valid:

```json
{"id": "refund-1", "input": "How long do refunds take?", "expected_output": "5 days"}
```

```json
{"id": "order-7", "input": {"question": "Where is my order?", "order_id": 7}, "metadata": {"topic": "orders"}}
```

Invalid:

| Line | Reason |
|---|---|
| `{"input": "Hello"}` | `id` is missing |
| `{"id": "a", "input": 5}` | `input` is not a string or object |
| `{"id": "a", "input": "Hi", "expected": "Hello"}` | Unknown field; rejecting it catches typing mistakes |

Values PostgreSQL cannot store, such as null characters, and nesting deeper than 100
levels are also rejected.

The content hash is SHA-256 over the parsed cases in file order, serialized with sorted
keys. Formatting changes do not create a version; changed content or order does.

## Target contract

```python
class Target(Protocol):
    async def invoke(self, request: TargetRequest) -> TargetResponse: ...
```

Request and response, which are also the HTTP target's JSON bodies:

```json
{"case_id": "refund-1", "input": "How long do refunds take?"}
```

```json
{"output": "Refunds take 5 days.", "contexts": ["Refund policy: 5 days"], "metadata": {"model": "demo"}}
```

- `output` is required and can be any JSON value. `contexts` and `metadata` are optional.
- An HTTP target sends the request with `POST`. A Python target is a function that takes the
  request as a `dict` and returns the response as a `dict`; it can be `async`.
- `expected_output` is never sent, so the application cannot see the answer.
- The engine measures latency around `invoke`. Timeouts, non-2xx responses and invalid
  bodies become an application error on that case.
- There are no automatic retries, because they would hide errors and distort latency.

## Metric contract

```python
class Metric(Protocol):
    name: str
    version: str
    kind: Literal["deterministic", "llm_judge"]

    async def score(self, case: TestCase, response: TargetResponse) -> MetricScore: ...
```

Example score, with `value` between 0 and 1:

```json
{"metric": "exact_match", "version": "1", "kind": "deterministic", "value": 0.0, "passed": false, "reason": "Expected \"5 days\", got \"3 days\""}
```

A metric also validates its settings, reports a snapshot of them for the run record, and
says what data a case is missing. New metrics are listed in `metrics/registry.py`; the
engine does not change.

The version changes whenever scoring behaviour changes. Latency and error rate are
measured by the engine, so they are not `Metric` implementations.

## Aggregation

| Situation | Treatment |
|---|---|
| Application error | Every metric for the case is 0 and failed |
| Evaluator error | No score; excluded from the mean and counted as `evaluator_errors` |

- **Metric mean and pass rate:** over scored cases, always shown with that count.
- **Error rate:** application errors divided by all cases.
- **Latency p50 and p95:** nearest-rank percentiles over cases that returned a valid
  response. Higher concurrency can increase the measured latency.

## Comparison and thresholds

Runs are comparable when both are completed and have the same dataset content hash,
metric names, metric versions and metric settings. Otherwise the comparison is refused.

Example run configuration. The `[thresholds]` section is added in Phase 6 and rejected until
then, so that a gate is never silently ignored:

```toml
dataset = "support-questions"
application = "support-bot"
prompt_version = "v2"

[target]
type = "http"
url = "http://localhost:9000/answer"
timeout_seconds = 30
auth_token_env = "SUPPORT_BOT_TOKEN"

[engine]
concurrency = 4

[[metrics]]
name = "exact_match"

[thresholds]
exact_match_pass_rate = { max_drop = 0.03, min_value = 0.80 }
error_rate = { max_increase = 0.01 }
latency_p95 = { max_increase_ratio = 0.20 }
```

A value exactly on its threshold passes. Rates are fractions: `0.03` means three
percentage points. Thresholds are not part of the compatibility check because they do
not affect scores.

If either run has evaluator errors, the gate reports an execution error rather than a
pass, because missing scores could hide a regression.

| Exit code | Meaning |
|---|---|
| 0 | Completed; no regression |
| 1 | Regression detected |
| 2 | Invalid input, incompatible runs, missing baseline or execution error |

## Database schema

| Table | Key columns | Constraints |
|---|---|---|
| `datasets` | `id`, `name` | `name` unique |
| `dataset_versions` | `id`, `dataset_id`, `version`, `content_hash`, `case_count`, `created_at` | (`dataset_id`, `version`) and (`dataset_id`, `content_hash`) unique |
| `test_cases` | `id`, `dataset_version_id`, `case_id`, `position`, `input`, `has_expected_output`, `expected_output`, `metadata` | (`dataset_version_id`, `case_id`) unique |
| `runs` | `id`, `dataset_version_id`, `application`, `prompt_version`, `config`, `status`, `aggregates`, `started_at`, `finished_at` | `status`: pending, running, completed or failed |
| `case_results` | `id`, `run_id`, `test_case_id`, `output`, `contexts`, `metadata`, `latency_ms`, `error` | (`run_id`, `test_case_id`) unique |
| `metric_scores` | `id`, `case_result_id`, `metric`, `version`, `kind`, `value`, `passed`, `reason`, `error` | (`case_result_id`, `metric`) unique |
| `baselines` | `application`, `dataset_id`, `run_id`, `updated_at` | (`application`, `dataset_id`) primary key |

`has_expected_output` separates an expected answer of `null` from no expected answer.
Variable JSON values use JSONB. Fields used for filtering are normal columns.

## CI operation

A CI machine cannot see a developer's database, so runs can be exported to versioned
JSON files. The gate compares a new run with a baseline file kept in the application's
repository. Updating that file is a normal, reviewable change.

A run can also read its dataset from a file (`dataset_file`) instead of the database.

## Security

- Configuration holds the *name* of a secret's environment variable, never its value.
- URLs with a user name or password are rejected. Do not put tokens in the query string,
  because the URL is part of the run record.
- Python callable targets work only from the CLI. Through the API they would allow
  remote code execution.
- The API calls only allowlisted HTTP targets, to prevent requests to internal services.
- Datasets and outputs may contain private data. Exports should be reviewed before
  being committed to a public repository.
