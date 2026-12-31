# Changelog

Based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/). Versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- Product requirements, architecture, decisions and roadmap
- Contribution guide, issue templates and pull request template
- Python project with an `evalforge --version` command
- Settings from environment variables, with errors that never show rejected values
- Local PostgreSQL through Docker Compose
- Continuous integration with linting, type checks and PostgreSQL tests
- JSONL dataset validation that reports every problem with its line and field
- Immutable dataset versions, and `dataset import`, `list` and `show` commands
- HTTP and Python targets for connecting an application
- Exact match, keyword and JSON Schema metrics, plus error rate and latency
- `evalforge run`, configured with a TOML file, and a demo application
