# Production ML Repository Builder

Three skills that create and check Python machine learning repositories built for
production: a clean `src` package, typed configuration, tests with 90% branch coverage,
Ruff and mypy quality gates, GitHub Actions workflows, and beginner-friendly docs.

| Skill | Use it to |
| --- | --- |
| `create-mlops-project` | Design and generate a new repository adapted to your ML problem |
| `scaffold-mlops-baseline` | Generate a repeatable, generic baseline with one command |
| `validate-mlops-project` | Check a repository against the profile contract and list fixes |

## Profiles

- `python-ml`: local Python ML project, no MLflow or Databricks.
- `mlflow-local`: adds MLflow tracking, evaluation, artifacts and optional registry use,
  with MLflow AI Gateway kept disabled.
- `databricks-mlops`: adds Unity Catalog, Databricks Asset Bundles, Jobs, approval gates,
  Model Serving smoke tests and a production monitoring workflow.

## Shared files

- `shared/references/`: the standards each skill follows (architecture, configuration,
  quality, testing, MLflow, MLflow security, Databricks).
- `shared/scripts/validate_project_quality.py`, `validate_project_code.py` and
  `validate_project_platform.py`: the read-only validator, split into three standalone
  scripts that together run every check (layout and tooling; configuration, code and
  files; workflows, MLflow and Databricks).

## Requirements

Python 3.12 or 3.13 and `uv`. The scripts declare their own dependencies (PyYAML for the
validator), so `uv run --script <file>` installs them. Without `uv`, use Python 3.12+ with
PyYAML installed. Nothing needs credentials; Databricks and registry checks are only run
against infrastructure the user authorizes.
