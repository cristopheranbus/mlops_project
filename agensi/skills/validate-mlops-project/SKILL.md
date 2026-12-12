---
name: validate-mlops-project
description: Checks a Python ML repository against the production MLOps contract for its profile (python-ml, mlflow-local, or databricks-mlops) and explains every error and warning with a fix. Use when the user asks to validate, audit, review, or check an MLOps or ML project structure, its quality gates, CI workflows, or MLflow and Databricks setup.
summary: Audit an ML repository's structure, quality gates, CI, and MLflow or Databricks setup, with fixes.
version: "{{VERSION}}"
tags: [mlops, validation, audit, python, ruff, mypy, ci, mlflow, databricks]
use_cases:
  - Check a generated ML repository before its first pull request
  - Find missing quality gates, tests, or workflows in an existing ML project
  - Confirm MLflow AI Gateway stays disabled in an MLflow project
---

# Validate MLOps Project

Run the read-only validator, shipped as three standalone scripts, and turn their reports
into a short list of fixes:

- `shared/scripts/validate_project_quality.py`: layout, pyproject, Ruff, mypy, tests.
- `shared/scripts/validate_project_code.py`: configuration files, Python code, secrets in files.
- `shared/scripts/validate_project_platform.py`: GitHub workflows, MLflow, Databricks.

Requires: Python 3.12 or 3.13 with `uv` (or PyYAML installed). No credentials.

## Steps

1. Resolve the repository path. Use `--profile auto` when the repository has a
   `.mlops-profile` file; otherwise ask which profile applies, or pick `python-ml` if the
   project has no MLflow or Databricks code and say so.
2. Run all three scripts unchanged, each as
   `uv run --script <script> <repository> --profile <profile>`
   (or `python3 <script> ...`). They never modify files.
3. Read each output's lines `ERROR [code] message` and `WARNING [code] message` and its
   final `Result: N error(s), M warning(s)`, and add the three results up. Exit code 1
   means that script found at least one error.
4. Group the issues by area (layout, configuration, quality settings, tests, workflows,
   MLflow, Databricks). For each, explain in plain words what is missing and the smallest
   change that fixes it, using `shared/references/` for the expected standard.
5. Change files only if the user asks. After changes, run the validator again and report
   the new result.

## Example

Output:
`Profile: python-ml`
`ERROR [ruff-config] Ruff required selectors are missing: ANN, S`
`Result: 1 error(s), 0 warning(s)`

Answer: "One error: Ruff doesn't enable the type-annotation (ANN) and security (S) rules.
Add them to `[tool.ruff.lint] select` in `pyproject.toml`, then run `uv run ruff check .`."

## Do not

- Report Databricks, registry, or serving checks as passed; this validator is offline.
- Hide warnings, or call a project valid while errors remain.
