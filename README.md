# trillions

## Development Setup

### Pre-commit hooks

This repo uses [pre-commit](https://pre-commit.com/) to run ruff linting on `agents/` and `jobs/` before each commit.

```bash
pip install pre-commit
pre-commit install
```

The ruff version in `.pre-commit-config.yaml` is pinned to match CI. When bumping the version, update both `.pre-commit-config.yaml` and the CI workflows (`lint-agents.yml`, `lint-jobs.yml`) together.
