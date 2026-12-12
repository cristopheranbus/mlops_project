---
name: create-mlops-project
description: Designs and creates a new production-oriented Python ML or MLOps repository adapted to the user's problem, with a local, MLflow, or Databricks profile, tests, CI, and docs. Use when the user asks to start, bootstrap, or set up a new ML project, ML repository, or MLOps pipeline; do not use for ordinary Python packages or for changing an existing repository.
summary: Turn an ML problem contract into a new, tested, production-ready Python repository.
version: "{{VERSION}}"
tags: [mlops, machine-learning, python, mlflow, databricks, scikit-learn, ci, testing]
use_cases:
  - Start a new classification or regression project with tests and CI from day one
  - Add MLflow tracking and evaluation to a new project from the start
  - Set up a Databricks MLOps repository with bundles, jobs, approval gates, and serving checks
---

# Create MLOps Project

Create a new, independent repository adapted to the user's ML problem. Do not copy an
existing project or treat a previous repository as a template.

Requires: Python 3.12 or 3.13 and `uv` on the user's machine. No credentials.

## Choose the generation mode

- Use this skill for domain-specific implementations: follow the shared references, create
  the complete project, and tailor data, features, modeling, and acceptance gates.
- When the user wants a deterministic, generic starting structure or one command they can
  repeat, use the `scaffold-mlops-baseline` skill instead.

## Gather the contract

Confirm or safely infer these inputs before generating files: project name, importable
package name, empty destination, problem type, data sources, target, framework, primary
metric, acceptance thresholds, Python version, coverage target, and one profile:

- `python-ml`: local Python ML project without MLflow or Databricks.
- `mlflow-local`: local project with MLflow tracking, evaluation, artifacts, and optional
  registry behavior.
- `databricks-mlops`: local development plus MLflow, Unity Catalog, Databricks Asset
  Bundles, Jobs, approval gates, Model Serving, and smoke tests.

Ask only for missing choices that materially change the result. Default to Python 3.12,
`uv`, 90% branch coverage, and the smallest profile that satisfies the request.

## Create safely

1. Resolve the destination to an absolute path.
2. Create a missing destination, but do not overwrite, delete, or repurpose a non-empty
   destination without the user's explicit permission.
3. Read `shared/references/architecture.md`, `shared/references/configuration.md`,
   `shared/references/quality.md`, and `shared/references/testing.md`.
4. For `mlflow-local`, also read `shared/references/mlflow.md` and
   `shared/references/mlflow-security.md`.
5. For `databricks-mlops`, read `shared/references/mlflow.md`,
   `shared/references/mlflow-security.md`, and `shared/references/databricks.md`.
6. Generate the project from the selected standards and the user's domain contract. Keep
   one primary package under `src`, route reusable code through it, and make notebooks
   thin entry points into package workflows. Generate the numbered quality and security
   workflows for every profile; add the Databricks validation/deployment and production
   monitoring workflows for `databricks-mlops`. Generate beginner-facing instructions for
   the first local result, configuration changes, tests, CI evidence, and the boundary
   between versioned files and hosted repository settings.
7. Record the chosen profile in `.mlops-profile` so validation is reproducible.
8. Run the three bundled validator scripts unchanged: `shared/scripts/validate_project_quality.py`,
   `shared/scripts/validate_project_code.py`, and `shared/scripts/validate_project_platform.py`,
   each as `uv run --script <script> <destination> --profile <profile>` (or `python3 <script>
   ...` with PyYAML installed). They only read files; the project is valid when all three
   report `0 error(s)`.
9. Run every applicable local quality command (`uv lock`, `uv sync --locked`,
   `uv run ruff check .`, `uv run ruff format --check .`, `uv run mypy`, `uv run pytest`),
   fix failures, and validate again.

## Example

Request: "Create ./churn_model: binary classification on CSV data, target `churned`,
scikit-learn, ROC AUC at least 0.80, profile python-ml, with a first local training run on
synthetic data."

Result: a new `churn_model` repository with `src/churn_model/` (config, data, features,
training, evaluation, inference), `configs/`, tests reaching 90% branch coverage, Ruff and
mypy settings, `.github/workflows/01-code-quality.yml` and `02-security.yml`, a README with
the first local run, and a validator report of `0 error(s)`.

## Completion contract

Return created components, assumptions, the selected profile, commands run, successful
checks, failed checks, and external checks not run. Never report Databricks, registry,
serving, or other external validation as successful without running it against
infrastructure the user authorized. Treat a mutation run without structured statistics as
failed, not as a perfect score. Do not expose secrets, create a remote repository, or
change GitHub-hosted security settings unless the user separately asks.
