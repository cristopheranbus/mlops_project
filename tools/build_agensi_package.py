"""Build the Agensi skill pack from the canonical skill, references, and scripts.

Agensi (agensi.io) lists SKILL.md skills. A ZIP with two or more SKILL.md files becomes a
skill pack: a root README.md whose title names the pack, a ``shared/`` folder for files
every skill can use, and one folder per skill under ``skills/``. Each script runs alone
from a temporary file, so the shipped scripts must not import package modules.
"""

from __future__ import annotations

import argparse
import ast
import re
import shutil
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKILL_ROOT = ROOT / "skills" / "create-mlops-project"
AGENSI_SOURCE = ROOT / "agensi"
DEFAULT_OUTPUT = ROOT / "dist" / "agensi"
PACK_DIRNAME = "create-mlops-project-pack"

# Distribution modes explain installing from the public repository, which an Agensi
# listing must not point buyers to (Agensi Terms 6.3a).
EXCLUDED_REFERENCES = frozenset({"distribution.md"})
SCAFFOLD_IMPORT = "from scripts.validate_project import RUFF_REQUIRED_SELECTORS\n"
VALIDATOR_HEADER = """#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = ["pyyaml>=6.0.2,<7"]
# ///
"""
SCAFFOLD_HEADER = """#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.12"
# dependencies = []
# ///
"""
# Agensi suggests keeping each script's logic under 20 KB; embedded data does not count.
SCRIPT_LOGIC_LIMIT = 20_000
_PATH_GUARD = """    root = root.resolve()
    if not root.is_dir():
        return "python-ml", [Issue("error", "path", f"Project directory does not exist: {root}")]
"""
QUALITY_DRIVER = (
    '''
def validate_project(root: Path, requested_profile: str = "auto") -> tuple[Profile, list[Issue]]:
    """Return the resolved profile and the layout, pyproject, Ruff and mypy issues."""
    issues: list[Issue] = []
'''
    + _PATH_GUARD
    + """
    profile = _infer_profile(root, requested_profile, issues)
    for relative in (
        "pyproject.toml",
        "uv.lock",
        "src",
        "tests",
        "README.md",
        ".gitignore",
        "docs/architecture.md",
        "docs/configuration.md",
        "docs/mypy.md",
        "docs/testing.md",
    ):
        _require(root, relative, issues)

    pyproject_path = root / "pyproject.toml"
    data = _load_pyproject(pyproject_path, issues) if pyproject_path.is_file() else {}
    issues.extend(
        Issue("error", "quality-config", f"Missing [tool.{tool_name}] configuration")
        for tool_name in ("ruff", "mypy", "pytest")
        if _tool_table(data, tool_name) is None
    )
    if _tool_table(data, "coverage") is None:
        issues.append(Issue("error", "coverage-config", "Missing [tool.coverage] configuration"))

    package = _primary_package(root, issues)
    test_files = list((root / "tests").rglob("test_*.py")) if (root / "tests").is_dir() else []
    if not test_files:
        issues.append(Issue("error", "tests", "No test_*.py files found"))

    dependencies = _dependency_strings(data)
    _validate_ruff_configuration(data, profile, dependencies, issues)
    _validate_mypy_configuration(root, data, package, dependencies, issues)
    if profile in {"mlflow-local", "databricks-mlops"} and not any(
        item.startswith("mlflow") for item in dependencies
    ):
        issues.append(Issue("error", "mlflow", "MLflow profile requires an mlflow dependency"))
    return profile, issues
"""
)
CODE_DRIVER = (
    '''
def validate_project(root: Path, requested_profile: str = "auto") -> tuple[Profile, list[Issue]]:
    """Return the resolved profile and the configuration, Python code and file issues."""
'''
    + _PATH_GUARD
    + """
    # Profile, pyproject and package problems are reported by validate_project_quality.py.
    reported_elsewhere: list[Issue] = []
    profile = _infer_profile(root, requested_profile, reported_elsewhere)
    pyproject_path = root / "pyproject.toml"
    data = (
        _load_pyproject(pyproject_path, reported_elsewhere) if pyproject_path.is_file() else {}
    )
    package = _primary_package(root, reported_elsewhere)
    issues: list[Issue] = []
    _validate_configuration(root, package, profile, _dependency_strings(data), issues)
    _validate_python_layout(root, issues)
    _scan_files(root, issues)
    return profile, issues
"""
)
PLATFORM_DRIVER = (
    '''
def validate_project(root: Path, requested_profile: str = "auto") -> tuple[Profile, list[Issue]]:
    """Return the resolved profile and the workflow, MLflow and Databricks issues."""
'''
    + _PATH_GUARD
    + """
    # Profile and package problems are reported by validate_project_quality.py.
    reported_elsewhere: list[Issue] = []
    profile = _infer_profile(root, requested_profile, reported_elsewhere)
    package = _primary_package(root, reported_elsewhere)
    issues: list[Issue] = []
    _validate_workflows(root, profile, issues)
    if profile in {"mlflow-local", "databricks-mlops"}:
        for relative in ("docs/mlflow.md", "docs/mlflow-security.md", "tests/integration"):
            _require(root, relative, issues)
        _validate_mlflow(root, package, issues)
        _validate_mlflow_security(root, issues)
    if profile == "databricks-mlops":
        for relative in (
            "databricks.yml",
            "docs/databricks.md",
            "docs/operations.md",
            "docs/release-checklist.md",
            "docs/rollback.md",
            "tests/external",
        ):
            _require(root, relative, issues)
        _validate_databricks(root, package, issues)
    return profile, issues
"""
)
_RUN_ALL = "Run all three validate_project_*.py scripts for a full check."
VALIDATOR_PARTS = {
    "validate_project_quality.py": (
        "Validate project layout, pyproject, Ruff and mypy settings without modifying "
        "the project. " + _RUN_ALL,
        QUALITY_DRIVER,
    ),
    "validate_project_code.py": (
        "Validate configuration files, Python code and repository files without modifying "
        "the project. " + _RUN_ALL,
        CODE_DRIVER,
    ),
    "validate_project_platform.py": (
        "Validate GitHub workflows and the MLflow and Databricks setup without modifying "
        "the project. " + _RUN_ALL,
        PLATFORM_DRIVER,
    ),
}
REPLACED_DEFINITIONS = frozenset({"validate_project"})
KEPT_TAIL = ("_format_issues", "main")
EXECUTABLE_SUFFIXES = frozenset(
    {
        ".exe",
        ".dll",
        ".so",
        ".dylib",
        ".bin",
        ".app",
        ".dmg",
        ".msi",
        ".deb",
        ".rpm",
        ".wasm",
        ".class",
        ".jar",
        ".war",
    }
)
# Patterns that fail Agensi's security scan (dangerous commands and prompt injection).
FORBIDDEN_PATTERNS = (
    re.compile(r"os\.system\s*\("),
    re.compile(r"shell\s*=\s*True"),
    re.compile(r"chmod\s+777"),
    re.compile(r"curl[^\n|]*\|\s*(ba)?sh"),
    re.compile(r"rm\s+-rf\s+/(\s|$)"),
    re.compile(r"ignore (all )?previous instructions", re.IGNORECASE),
    re.compile(r"do not tell the user", re.IGNORECASE),
    re.compile(r"\bsecretly\b", re.IGNORECASE),
)
SKILL_NAME = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
FIXED_TIMESTAMP = (2026, 1, 1, 0, 0, 0)


def project_version(root: Path = ROOT) -> str:
    """Return the version declared in pyproject.toml."""
    with (root / "pyproject.toml").open("rb") as stream:
        pyproject = tomllib.load(stream)
    return str(pyproject["project"]["version"])


def ruff_selectors_source(validator_source: str) -> str:
    """Return the source of the RUFF_REQUIRED_SELECTORS assignment in the validator."""
    tree = ast.parse(validator_source)
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        names = {target.id for target in node.targets if isinstance(target, ast.Name)}
        if "RUFF_REQUIRED_SELECTORS" in names:
            segment = ast.get_source_segment(validator_source, node)
            if segment is not None:
                return segment
    message = "RUFF_REQUIRED_SELECTORS not found in validate_project.py"
    raise ValueError(message)


def standalone_scaffold(scaffold_source: str, validator_source: str) -> str:
    """Inline the selectors the scaffolder imports so it runs as a single file."""
    if SCAFFOLD_IMPORT not in scaffold_source:
        message = "scaffold_project.py no longer imports RUFF_REQUIRED_SELECTORS as expected"
        raise ValueError(message)
    inlined = ruff_selectors_source(validator_source) + "\n"
    return SCAFFOLD_HEADER + scaffold_source.replace(SCAFFOLD_IMPORT, inlined, 1)


def _node_source(lines: list[str], node: ast.stmt) -> str:
    """Return a top-level statement's source, decorators included."""
    decorators = getattr(node, "decorator_list", [])
    start = min([node.lineno, *(item.lineno for item in decorators)])
    end = node.end_lineno or node.lineno
    return "".join(lines[start - 1 : end])


def _defined_name(node: ast.stmt) -> str | None:
    if isinstance(node, ast.FunctionDef | ast.ClassDef):
        return node.name
    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
        return node.target.id
    if isinstance(node, ast.Assign) and len(node.targets) == 1:
        target = node.targets[0]
        return target.id if isinstance(target, ast.Name) else None
    return None


def _referenced_names(tree: ast.AST) -> set[str]:
    names = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
    # cast("Profile", ...) and string annotations name definitions in strings.
    names |= {
        node.value
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    }
    return names


def _is_main_guard(node: ast.stmt) -> bool:
    return isinstance(node, ast.If) and "__main__" in ast.unparse(node.test)


def split_validator(validator_source: str) -> dict[str, str]:
    """Split the validator into standalone scripts that together run every check."""
    tree = ast.parse(validator_source)
    lines = validator_source.splitlines(keepends=True)
    header: list[str] = []
    definitions: dict[str, ast.stmt] = {}
    order: list[str] = []
    tail: list[str] = []
    for node in tree.body:
        name = _defined_name(node)
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant):
            continue
        if isinstance(node, ast.Import | ast.ImportFrom) or (
            isinstance(node, ast.If) and not _is_main_guard(node)
        ):
            header.append(_node_source(lines, node))
        elif _is_main_guard(node):
            tail.append(_node_source(lines, node))
        elif name is not None and name not in REPLACED_DEFINITIONS:
            definitions[name] = node
            order.append(name)
        elif name is None:
            message = f"unexpected top-level statement at line {node.lineno}"
            raise ValueError(message)

    parts: dict[str, str] = {}
    for filename, (docstring, driver) in VALIDATOR_PARTS.items():
        pending = _referenced_names(ast.parse(driver)) | set(KEPT_TAIL)
        kept: set[str] = set()
        while pending:
            name = pending.pop()
            if name in definitions and name not in kept:
                kept.add(name)
                pending |= _referenced_names(definitions[name])
        body = [_node_source(lines, definitions[name]) for name in order if name in kept]
        body_text = "\n\n".join(item.rstrip("\n") + "\n" for item in body)
        parts[filename] = (
            VALIDATOR_HEADER
            + f'"""{docstring}"""\n\n'
            + "".join(header)
            + "\n\n"
            + body_text
            + "\n"
            + driver.lstrip("\n")
            + "\n\n"
            + "".join(tail)
        )
    return parts


def script_logic_size(script_source: str) -> int:
    """Return the bytes of function and class code, which Agensi's 20 KB guideline counts."""
    tree = ast.parse(script_source)
    lines = script_source.splitlines(keepends=True)
    return sum(
        len(_node_source(lines, node).encode("utf-8"))
        for node in tree.body
        if isinstance(node, ast.FunctionDef | ast.ClassDef)
    )


def frontmatter(skill_text: str) -> dict[str, str]:
    """Return the top-level scalar keys of a SKILL.md frontmatter block."""
    if not skill_text.startswith("---\n"):
        message = "SKILL.md must start with a frontmatter block"
        raise ValueError(message)
    block, separator, _ = skill_text[4:].partition("\n---\n")
    if not separator:
        message = "SKILL.md frontmatter is not closed"
        raise ValueError(message)
    fields: dict[str, str] = {}
    for line in block.splitlines():
        key, colon, value = line.partition(":")
        if colon and key and not key.startswith((" ", "-")):
            fields[key.strip()] = value.strip()
    return fields


def check_package(pack: Path) -> list[str]:
    """Return Agensi packaging problems found in a built pack folder."""
    problems: list[str] = []
    readme = pack / "README.md"
    if not readme.read_text(encoding="utf-8").startswith("# "):
        problems.append("README.md must start with a '# Title' line")
    skill_files = sorted(pack.glob("skills/*/SKILL.md"))
    if len(skill_files) < 2:
        problems.append("a skill pack needs at least two SKILL.md files")
    for skill_file in skill_files:
        fields = frontmatter(skill_file.read_text(encoding="utf-8"))
        name = fields.get("name", "")
        if name != skill_file.parent.name or not SKILL_NAME.fullmatch(name):
            problems.append(f"{skill_file}: name must match its folder in lowercase-hyphen form")
        if not fields.get("description"):
            problems.append(f"{skill_file}: description is required")
    for path in sorted(pack.rglob("*")):
        if not path.is_file():
            continue
        if path.suffix.lower() in EXECUTABLE_SUFFIXES:
            problems.append(f"{path}: executable files are rejected")
            continue
        text = path.read_text(encoding="utf-8")
        problems.extend(
            f"{path}: contains a pattern Agensi rejects ({pattern.pattern})"
            for pattern in FORBIDDEN_PATTERNS
            if pattern.search(text)
        )
        if path.suffix == ".py" and script_logic_size(text) > SCRIPT_LOGIC_LIMIT:
            problems.append(f"{path}: script logic is over Agensi's 20 KB guideline")
        if "{{VERSION}}" in text:
            problems.append(f"{path}: version placeholder was not replaced")
    return problems


def build_pack(output: Path = DEFAULT_OUTPUT, root: Path = ROOT) -> Path:
    """Assemble the pack folder under ``output`` and return its path."""
    skill_root = root / "skills" / "create-mlops-project"
    agensi_source = root / "agensi"
    version = project_version(root)
    pack = output / PACK_DIRNAME
    if pack.exists():
        shutil.rmtree(pack)
    pack.mkdir(parents=True)

    readme = (agensi_source / "README.md").read_text(encoding="utf-8")
    (pack / "README.md").write_text(readme, encoding="utf-8")
    for skill_file in sorted((agensi_source / "skills").glob("*/SKILL.md")):
        target = pack / "skills" / skill_file.parent.name / "SKILL.md"
        target.parent.mkdir(parents=True)
        text = skill_file.read_text(encoding="utf-8").replace("{{VERSION}}", version)
        target.write_text(text, encoding="utf-8")

    references = pack / "shared" / "references"
    references.mkdir(parents=True)
    for reference in sorted((skill_root / "references").glob("*.md")):
        if reference.name not in EXCLUDED_REFERENCES:
            shutil.copyfile(reference, references / reference.name)

    scripts = skill_root / "scripts"
    validator_source = (scripts / "validate_project.py").read_text(encoding="utf-8")
    scaffold_source = (scripts / "scaffold_project.py").read_text(encoding="utf-8")
    shared_scripts = pack / "shared" / "scripts"
    shared_scripts.mkdir(parents=True)
    for filename, script in split_validator(validator_source).items():
        (shared_scripts / filename).write_text(script, encoding="utf-8")
    scaffold_target = pack / "skills" / "scaffold-mlops-baseline" / "scripts"
    scaffold_target.mkdir(parents=True)
    (scaffold_target / "scaffold_project.py").write_text(
        standalone_scaffold(scaffold_source, validator_source), encoding="utf-8"
    )
    return pack


def write_zip(pack: Path, archive: Path) -> Path:
    """Write a reproducible ZIP with the pack contents at its root."""
    archive.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
        for path in sorted(pack.rglob("*")):
            if not path.is_file():
                continue
            info = zipfile.ZipInfo(path.relative_to(pack).as_posix(), FIXED_TIMESTAMP)
            mode = 0o755 if path.suffix == ".py" else 0o644
            info.external_attr = (0o100000 | mode) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            bundle.writestr(info, path.read_bytes())
    return archive


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    output = args.output.resolve()
    pack = build_pack(output)
    problems = check_package(pack)
    if problems:
        message = "Agensi package check failed:\n" + "\n".join(problems)
        raise SystemExit(message)
    archive = write_zip(pack, output / f"create-mlops-project-agensi-{project_version()}.zip")
    print(f"Built {archive}")  # noqa: T201
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
