# Agensi listing draft

Texto para el formulario de agensi.io/dashboard/submit. El listado va en inglés, como el
resto del marketplace. No incluye enlaces a otros sitios, porque Agensi los envía a
revisión manual y sus términos (6.3a) no permiten dirigir compradores a otra versión.
El precio, las categorías finales, la cuenta y la publicación los decide el mantenedor.

## Name (max. 60)

Production ML Repository Builder

## Summary (max. 300, one sentence)

Creates and checks production-ready Python ML repositories with a clean package layout,
typed configuration, 90% branch-coverage tests, Ruff and mypy gates, GitHub Actions
workflows, and an optional MLflow or Databricks profile.

## What it does (3 to 6 items, each starting with a verb)

- Designs a new ML repository from your problem contract: data, target, metric, thresholds.
- Generates a repeatable baseline in one command for local, MLflow, or Databricks projects.
- Sets up Ruff, strict mypy, pytest with 90% branch coverage, and numbered CI workflows.
- Keeps MLflow AI Gateway disabled and flags secrets in configuration files.
- Validates any repository against its profile and explains each error with a fix.

## Description (About this skill)

Starting an ML repository the right way takes dozens of decisions that usually end up
scattered across notebooks, scripts, and team habits: package layout, configuration,
reproducibility, tests, coverage, experiment tracking, approval gates, and operations.
This pack turns those decisions into an explicit contract and generates a new repository
that follows it.

**How it works.** The pack has three skills that share the same standards and validator:

- **create-mlops-project** asks for the few inputs that matter (problem type, data, target,
  framework, metric, thresholds, profile) and writes a complete repository tailored to
  your problem, then validates it and runs the quality commands.
- **scaffold-mlops-baseline** runs a bundled script that creates the same generic skeleton
  every time, for teams that want one starting layout.
- **validate-mlops-project** runs a read-only validator on an existing repository and
  turns its report into a short list of fixes.

**Profiles.** `python-ml` (local only), `mlflow-local` (MLflow tracking, evaluation and
artifacts), and `databricks-mlops` (Unity Catalog, Databricks Asset Bundles, Jobs,
approval gates, Model Serving smoke tests, production monitoring workflow).

**Tools it uses.** Python 3.12, uv, Ruff, mypy, pytest with property-based tests, GitHub Actions,
scikit-learn, MLflow, and Databricks.

**Why not just prompt for it.** A prompt gives a different layout every time and nobody
checks it. This pack follows written standards and ends every run with a validator that
checks 25 kinds of structural, quality, and security rules, so the result is the same quality whether it is your
first project or your twentieth.

**Use cases.** Bootstrapping a classification or forecasting project with CI on day one;
adding MLflow tracking from the start; giving a team one repository standard; auditing
an existing ML repository before its first review.

**Limitations.** The deterministic baseline is a skeleton, not domain logic: use the
adaptive skill to get data, features, and models written for your problem. Databricks,
model registry, and serving checks are never reported as passed unless they are run
against infrastructure you authorize. The skills don't create remote repositories or
change hosted GitHub settings.

## Who it's for (up to 4)

- **ML engineers** get a tested, typed repository in minutes. Sample request: "Create
  ./churn_model for binary classification on CSV data, target churned, ROC AUC 0.80,
  profile python-ml."
- **MLOps and platform teams** get one standard layout and a validator for every new
  project. Sample request: "Scaffold an mlflow-local baseline named demand-forecasting."
- **Data scientists moving to production** get a guided path from notebook to package
  with beginner-friendly docs. Sample request: "Turn my fraud-detection idea into a
  production-ready repository with MLflow tracking."
- **Tech leads reviewing ML code** get a quick structural audit. Sample request:
  "Validate ./risk_model and tell me what's missing."

## See it in action

Request: "Give me an mlflow-local baseline in ./forecasting named demand-forecasting,
then check it."

Result:

```text
$ uv run --script scaffold_project.py ./forecasting --name demand-forecasting --profile mlflow-local
Resolved 105 packages
Created ./forecasting

$ uv run --script validate_project_quality.py ./forecasting --profile mlflow-local
Profile: mlflow-local
Result: 0 error(s), 0 warning(s)
(validate_project_code.py and validate_project_platform.py: 0 error(s), 0 warning(s))

forecasting/
  .github/workflows/01-code-quality.yml
  .github/workflows/02-security.yml
  .mlops-profile
  README.md
  configs/base.yaml, configs/local.yaml
  docs/architecture.md, configuration.md, mlflow.md, mlflow-security.md, mypy.md, testing.md
  pyproject.toml, uv.lock
  src/demand_forecasting/config/{models,loader,hashing}.py
  src/demand_forecasting/tracking/mlflow.py
  src/demand_forecasting/workflows/train.py
  tests/test_project.py, tests/integration/test_mlflow.py
```

The agent then reports the profile, the validator result, and the next commands from the
generated README: `uv sync --locked` and `uv run pytest`.

## Compatibility note

Requires Python 3.12 or 3.13 and uv. No API keys or credentials. Databricks features need
your own Databricks workspace.

## Technical details

- Files written: only inside the destination folder you choose; non-empty folders are
  refused.
- Scripts: `scaffold_project.py` (standard library, runs `uv lock` in the new project) and
  three read-only validator scripts (`validate_project_quality.py`, `validate_project_code.py`,
  `validate_project_platform.py`, need PyYAML). All declare dependencies with PEP 723
  metadata for `uv run --script`, and each stays under 20 KB of logic.
- Network: `uv lock` downloads package metadata from the Python package index when the
  baseline is created; `--skip-lock` avoids it.

## Categories (up to 3, the first sets the category page)

Suggested: Data & Databases, then a coding or developer-tools category. Choose from the
form's list.

## Tags and use cases

mlops, machine-learning, python, mlflow, databricks, scikit-learn, ci-cd, testing,
project-template, uv, ruff, mypy

## Limitations and FAQ

- **Does it train a model for me?** The adaptive skill writes the training code for your
  problem; the baseline only creates the structure.
- **Can I use it on an existing repository?** Use the validator skill to audit it. The
  generators only write into a new or empty folder.
- **Does it need Databricks?** Only the `databricks-mlops` profile does, and only for
  checks you choose to run against your workspace.

## Price

To be set by the maintainer. The same skill is public under Apache-2.0, so a free listing
is the simplest option; a similar MLOps audit skill on Agensi sells for $9.99.
