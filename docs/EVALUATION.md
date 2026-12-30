# Evaluation Guide

An evaluation needs three things: a [dataset](DATASETS.md), an application and a TOML
configuration file.

```bash
uv run evalforge run --config examples/support-bot/degraded.toml
```

```text
METRIC        KIND              PASSED  PASS RATE   MEAN
exact_match   deterministic        3/5      60.0%   0.60
keyword       deterministic        3/5      60.0%   0.60

Error rate:  20.0% (1 errors)
```

## Connect your application

Your application receives one case and returns one answer:

```json
{"case_id": "refund-time", "input": "How long do refunds take?"}
```

```json
{"output": "Refunds take 5 days."}
```

`output` can be any JSON value. You can also return `contexts` (a list of text) and
`metadata` (an object). Other fields are rejected.

**As a Python function.** The module is searched for next to the configuration file:

```toml
[target]
type = "python"
function = "my_app:answer"
```

```python
def answer(request: dict) -> dict:
    return {"output": my_application(request["input"])}
```

**Over HTTP.** EvalForge sends a `POST` request:

```toml
[target]
type = "http"
url = "http://127.0.0.1:9000/answer"
timeout_seconds = 30
auth_token_env = "MY_APP_TOKEN"
```

`auth_token_env` is optional. It names an environment variable whose value is sent as a
bearer token. If your API uses other fields, write a small Python function that calls it.

The [ai-recruiter example](../examples/ai-recruiter/README.md) does this for a real application.

To try HTTP with the demo, run `uv run python examples/support-bot/support_bot.py`, then use
`http.toml` in another terminal.

## Configuration

| Setting | Meaning |
|---|---|
| `dataset`, `dataset_version` | Stored dataset; the latest version by default |
| `dataset_file` | JSONL file to use instead of a stored dataset |
| `application`, `prompt_version` | Labels for what you are testing |
| `target.timeout_seconds` | Limit for each case. Default: 30 |
| `engine.concurrency` | Cases running at the same time, 1 to 100. Default: 4 |

File names are relative to the configuration file.

## Metrics

Add one `[[metrics]]` section for each metric.

| Name | Passes when | Settings |
|---|---|---|
| `exact_match` | The output equals `expected_output` | `ignore_case`, `strip_whitespace` |
| `keyword` | All required text is present and no forbidden text is | `required`, `forbidden`, `ignore_case` |
| `json_schema` | The output matches a JSON Schema | `schema_file`, `parse_text` |

- `keyword` also reads `required_keywords` and `forbidden_keywords` from the `metadata` of each
  case. It looks for text anywhere, so `5 days` is also found in `15 days`.
- `parse_text` is for applications that return JSON as text.

If a case lacks data that a metric needs, the run stops before calling the application.

## Reading the result

- **Pass rate** is the share of cases that passed. **Mean** is the average score, which can be
  partial for `keyword`.
- An **application error** (a crash, timeout or invalid response) fails every metric for that
  case.
- A **metric failure** gives no score. It is shown as a warning.

| Exit code | Meaning |
|---|---|
| 0 | The evaluation finished, even if some cases failed |
| 2 | Invalid configuration or dataset, or the application answered no case |
