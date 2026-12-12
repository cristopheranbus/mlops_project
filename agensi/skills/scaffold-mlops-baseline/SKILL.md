---
name: scaffold-mlops-baseline
description: Generates a deterministic, generic baseline for a new Python ML repository with one command, using the python-ml, mlflow-local, or databricks-mlops profile, then validates it. Use when the user wants a repeatable MLOps project skeleton, a quick starting structure, or the same layout every time; do not use when they want domain logic written for their problem.
summary: One command that creates a repeatable, validated MLOps repository skeleton.
version: "{{VERSION}}"
tags: [mlops, scaffolding, python, project-template, mlflow, databricks, uv]
use_cases:
  - Create the same starting layout for every new ML repository on a team
  - Get a validated skeleton before writing any model code
---

# Scaffold MLOps Baseline

Create a generic, deterministic project skeleton with the bundled script
`scripts/scaffold_project.py`. The baseline is intentionally generic: never present it as
finished domain logic.

Requires: Python 3.12 or 3.13 and `uv` on the user's machine. No credentials.

## Inputs

- Destination folder: must be missing or empty. The script refuses a non-empty folder;
  never empty one to get around that.
- `--name`: project name, for example `demand-forecasting`.
- `--package`: optional importable package name; defaults to the name with `_`.
- `--profile`: `python-ml` (default), `mlflow-local`, or `databricks-mlops`.
- `--skip-lock`: only when the user has no access to the package index; they must run
  `uv lock` later.

Never pass `--embed-skill`; it is not supported in this package.

## Steps

1. Confirm the destination, name, and profile with the user if they are not clear.
2. Run the script unchanged:
   `uv run --script scaffold_project.py <destination> --name <name> --profile <profile>`
   (or `python3 scaffold_project.py ...`). It writes only inside the destination and runs
   `uv lock` there unless `--skip-lock` is given.
3. Run the three shared validator scripts unchanged on the result:
   `shared/scripts/validate_project_quality.py`, `shared/scripts/validate_project_code.py`,
   and `shared/scripts/validate_project_platform.py`, each as
   `uv run --script <script> <destination> --profile <profile>`. Add up their results.
4. Report the created path, the profile, the validator result, and the next steps the
   generated README lists (`uv sync --locked`, `uv run pytest`).

## Example

Request: "Give me an mlflow-local baseline in ./forecasting named demand-forecasting."

Command: `uv run --script scaffold_project.py ./forecasting --name demand-forecasting
--profile mlflow-local`

Result: `Created /abs/path/forecasting`, then each validator script prints
`Profile: mlflow-local` and `Result: 0 error(s), 0 warning(s)`.

## Do not

- Overwrite, delete, or reuse a non-empty folder.
- Initialize git, create remote repositories, or change hosted settings.
- Claim that Databricks or MLflow registry checks passed; the baseline is checked offline.
