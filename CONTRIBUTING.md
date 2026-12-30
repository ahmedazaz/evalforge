# Contributing

## Workflow

1. Choose an issue from the current milestone. Phases are completed in order.
2. Create a branch from `main`: `feat/`, `fix/`, `docs/`, `test/` or `chore/` followed by
   a short name, such as `feat/jsonl-validation`.
3. Make the change with its tests and documentation.
4. Open a pull request that links the issue, for example `Closes #9`.
5. Merge after review and, from Phase 2, passing CI.

## Commit messages

Use `type: summary`, with one of the branch types above as the type:

```text
feat: report line numbers for invalid dataset rows
```

## Definition of done

- Acceptance criteria are met
- Important behaviour has tests, and they pass
- Documentation and `CHANGELOG.md` match the change
- The pull request shows how the result was verified

Record important technical choices in [docs/DECISIONS.md](docs/DECISIONS.md), and add an
entry to the [development log](docs/DEVELOPMENT_LOG.md) when a phase is completed.

Never commit secrets or private datasets. Development setup commands will be added in
Phase 2.
