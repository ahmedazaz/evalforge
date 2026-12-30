# Dataset Guide

A dataset is a UTF-8 JSONL file: one JSON object per line. The fields and rules are in
[Architecture](ARCHITECTURE.md#dataset-format), and
[`examples/support-questions.jsonl`](../examples/support-questions.jsonl) is a sample.

## Commands

```bash
uv run evalforge dataset import support-questions examples/support-questions.jsonl
uv run evalforge dataset list
uv run evalforge dataset show support-questions
uv run evalforge dataset show support-questions --version 1 --limit 20
```

Names use letters, digits, `.`, `_` and `-`, up to 100 characters.

## Versions

- New content creates the next version.
- Importing content that is already stored returns its existing version.
- Formatting, key order and blank lines do not matter. The order of the cases does.
- Stored versions are never changed.

## Errors

An invalid file stores nothing and exits with code 2. All problems are listed:

```text
$ uv run evalforge dataset import demo examples/invalid-dataset.jsonl
Invalid dataset: 4 problems found
- line 2: id: required field is missing
- line 3: id: duplicate id, first used on line 1
- line 4: expected: unknown field
- line 5: invalid JSON at column 27: Expecting value
```
