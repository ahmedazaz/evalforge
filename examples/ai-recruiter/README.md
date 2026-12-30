# Evaluate ai-recruiter-assistant

[ai-recruiter-assistant](https://github.com/ahmedazaz/ai-recruiter-assistant) reads a CV and
decides, for each job requirement, whether it is `met`, `not_met` or `unknown`. This example
checks those verdicts against the labels in its repository.

| Dataset | CVs | Cases | Use |
|---|---|---|---|
| `dev.jsonl` | 20 | 760 | While changing the application |
| `test.jsonl` | 30 | 1,140 | Final check only |

One case is one requirement of one job for one CV.

## Run it

The application must be running with its benchmark CVs loaded and matched. Put its API key in
`RECRUITER_API_KEY`, then:

```bash
uv run evalforge run --config examples/ai-recruiter/test.toml
```

Set `RECRUITER_API_URL` if the application is not on `http://127.0.0.1:8000`.

## Read the result

- **It scores stored results.** The run reads the latest match of each CV and does not call the
  model. After changing the application, match the CVs again before you evaluate.
- **`prompt_version` is a label you maintain.** The API does not report the prompt that produced
  a result, so update the label in the TOML file when the prompt changes.
- **Compare the pass rate with 70.9%, not with 0%.** That is the score on `test.jsonl` for always
  answering `unknown`. On `dev.jsonl` it is 70.7%.
- **The application's own evaluation reports 88.8% agreement on the test CVs.** EvalForge gave
  the same number on 2026-12-31: 1,012 of 1,140.
- **Check which results are stored.** On the same day `dev.jsonl` gave 87.6%, not the published
  88.6%. The stored development results closely match the figures of `match-v2`, a prompt that
  was tried later and rejected. `dev.toml` therefore has no `prompt_version`.
- **Latency is not the application's speed.** It only measures reading stored reports.
- **The labels were made by an LLM** and not checked by a person, so the pass rate measures
  agreement with those labels.

The CVs are synthetic, and the datasets contain no CV text.

## Rebuild the datasets

```bash
uv run examples/ai-recruiter/build_dataset.py PATH_TO_AI_RECRUITER_ASSISTANT
```

The current files come from commit `efec90c`.
