"""Tests for the Agensi skill pack built from the canonical skill."""

from __future__ import annotations

import importlib.util
import shutil
import subprocess
import sys
import zipfile
from collections import Counter
from typing import TYPE_CHECKING, Protocol, cast

import pytest
import yaml

from scripts.validate_project import validate_project
from tests.contract_cases import CONTRACT_CASES
from tests.project_factory import build_valid_project, write
from tools.build_agensi_package import (
    EXCLUDED_REFERENCES,
    SCAFFOLD_IMPORT,
    SCRIPT_LOGIC_LIMIT,
    VALIDATOR_PARTS,
    build_pack,
    check_package,
    frontmatter,
    project_version,
    script_logic_size,
    split_validator,
    standalone_scaffold,
    write_zip,
)

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

    from scripts.validate_project import Issue

EXPECTED_SKILLS = ("create-mlops-project", "scaffold-mlops-baseline", "validate-mlops-project")
VALIDATOR_SCRIPTS = tuple(VALIDATOR_PARTS)


class _ValidatorModule(Protocol):
    def validate_project(
        self, root: Path, requested_profile: str = ...
    ) -> tuple[str, list[Issue]]: ...


def _load_script(path: Path) -> _ValidatorModule:
    name = f"agensi_{path.stem}_{abs(hash(path))}"
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return cast("_ValidatorModule", module)


def _issue_keys(issues: list[Issue]) -> Counter[tuple[str, str, str]]:
    return Counter((issue.severity, issue.code, issue.message) for issue in issues)


@pytest.fixture
def pack(tmp_path: Path) -> Path:
    return build_pack(tmp_path / "out")


def test_built_pack_passes_the_agensi_checks(pack: Path) -> None:
    assert check_package(pack) == []
    assert sorted(path.parent.name for path in pack.glob("skills/*/SKILL.md")) == list(
        EXPECTED_SKILLS
    )
    assert (pack / "README.md").read_text(encoding="utf-8").startswith("# ")


def test_skill_frontmatter_is_valid_yaml_with_the_listing_fields(pack: Path) -> None:
    for skill_file in pack.glob("skills/*/SKILL.md"):
        _, block, body = skill_file.read_text(encoding="utf-8").split("---", maxsplit=2)
        metadata = yaml.safe_load(block)

        assert metadata["name"] == skill_file.parent.name
        assert len(metadata["description"]) > 80
        assert metadata["version"] == project_version()
        assert metadata["tags"]
        assert metadata["summary"]
        assert "Requires:" in body


def test_every_shared_reference_a_skill_names_is_shipped(pack: Path) -> None:
    for skill_file in pack.glob("skills/*/SKILL.md"):
        text = skill_file.read_text(encoding="utf-8")
        for token in text.split("`"):
            if token.startswith("shared/"):
                assert (pack / token).exists(), (skill_file, token)
    shipped = {path.name for path in (pack / "shared" / "references").iterdir()}
    assert not shipped & EXCLUDED_REFERENCES


def test_buyer_facing_text_has_no_links_to_other_sites(pack: Path) -> None:
    for path in (pack / "README.md", *pack.glob("skills/*/SKILL.md")):
        assert "http://" not in path.read_text(encoding="utf-8")
        assert "https://" not in path.read_text(encoding="utf-8")


def test_scripts_run_alone_from_an_isolated_folder(pack: Path, tmp_path: Path) -> None:
    isolated = tmp_path / "isolated"
    isolated.mkdir()
    scaffold = isolated / "scaffold.py"
    shutil.copyfile(pack / "skills/scaffold-mlops-baseline/scripts/scaffold_project.py", scaffold)
    project = tmp_path / "generated"

    created = subprocess.run(  # noqa: S603
        [sys.executable, "-I", str(scaffold), str(project), "--name", "demo", "--skip-lock"],
        capture_output=True,
        text=True,
        check=False,
        cwd=isolated,
    )
    assert created.returncode == 0, created.stderr

    for name in VALIDATOR_SCRIPTS:
        validator = isolated / f"isolated_{name}"
        shutil.copyfile(pack / "shared/scripts" / name, validator)
        validated = subprocess.run(  # noqa: S603
            [sys.executable, "-I", str(validator), str(project), "--profile", "auto"],
            capture_output=True,
            text=True,
            check=False,
            cwd=isolated,
        )
        assert validated.returncode == 0, (name, validated.stdout, validated.stderr)
        assert "Result: 0 error(s)" in validated.stdout


def test_every_script_stays_under_the_agensi_logic_guideline(pack: Path) -> None:
    scripts = sorted(pack.rglob("*.py"))

    assert {path.name for path in scripts} >= set(VALIDATOR_SCRIPTS)
    for path in scripts:
        assert script_logic_size(path.read_text(encoding="utf-8")) <= SCRIPT_LOGIC_LIMIT, path


def _break_pyproject(root: Path) -> None:
    write(root / "pyproject.toml", "[project\nname = broken\n")


def _remove_tests_and_docs(root: Path) -> None:
    shutil.rmtree(root / "tests")
    (root / "docs/mlflow.md").unlink()


def _unknown_profile_marker(root: Path) -> None:
    write(root / ".mlops-profile", "spark\n")


EXTRA_CASES: tuple[tuple[str, str, Callable[[Path], None]], ...] = (
    ("broken-pyproject", "python-ml", _break_pyproject),
    ("missing-tests-and-mlflow-docs", "mlflow-local", _remove_tests_and_docs),
    ("unknown-profile-marker", "databricks-mlops", _unknown_profile_marker),
)
SPLIT_CASES = (
    *(
        (f"valid-{profile}", profile, None)
        for profile in ("python-ml", "mlflow-local", "databricks-mlops")
    ),
    *((case.id, case.profile, case.mutate) for case in CONTRACT_CASES),
    *EXTRA_CASES,
)


@pytest.mark.parametrize(
    ("profile", "mutate"),
    [pytest.param(profile, mutate, id=case_id) for case_id, profile, mutate in SPLIT_CASES],
)
@pytest.mark.parametrize("requested", ["auto", "explicit"])
def test_split_validators_report_exactly_the_canonical_issues(
    pack: Path,
    tmp_path: Path,
    profile: str,
    mutate: Callable[[Path], None] | None,
    requested: str,
) -> None:
    root = build_valid_project(tmp_path / "project", profile)
    if mutate is not None:
        mutate(root)
    requested_profile = profile if requested == "explicit" else "auto"

    canonical_profile, canonical = validate_project(root, requested_profile)
    combined: list[Issue] = []
    for name in VALIDATOR_SCRIPTS:
        module = _load_script(pack / "shared/scripts" / name)
        part_profile, issues = module.validate_project(root, requested_profile)
        assert part_profile == canonical_profile
        combined.extend(issues)

    assert _issue_keys(combined) == _issue_keys(canonical)


def test_split_validators_each_report_a_missing_directory(pack: Path, tmp_path: Path) -> None:
    for name in VALIDATOR_SCRIPTS:
        module = _load_script(pack / "shared/scripts" / name)
        _, issues = module.validate_project(tmp_path / "missing")
        assert [issue.code for issue in issues] == ["path"]


def test_split_validator_rejects_unknown_top_level_statements() -> None:
    with pytest.raises(ValueError, match="unexpected top-level statement"):
        split_validator("x.y = 1\n")


def test_standalone_scaffold_refuses_to_embed_a_missing_skill(pack: Path, tmp_path: Path) -> None:
    scaffold = tmp_path / "scaffold.py"
    shutil.copyfile(pack / "skills/scaffold-mlops-baseline/scripts/scaffold_project.py", scaffold)
    project = tmp_path / "generated"

    result = subprocess.run(  # noqa: S603
        [sys.executable, "-I", str(scaffold), str(project), "--name", "demo", "--embed-skill"],
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode != 0
    assert "--embed-skill" in result.stderr
    assert not project.exists()


def test_zip_holds_the_pack_at_its_root_with_executable_scripts(pack: Path, tmp_path: Path) -> None:
    archive = write_zip(pack, tmp_path / "pack.zip")

    with zipfile.ZipFile(archive) as bundle:
        names = set(bundle.namelist())
        modes = {info.filename: info.external_attr >> 16 for info in bundle.infolist()}

    assert "README.md" in names
    assert {f"skills/{name}/SKILL.md" for name in EXPECTED_SKILLS} <= names
    assert all(modes[f"shared/scripts/{name}"] & 0o111 for name in VALIDATOR_SCRIPTS)
    assert not modes["README.md"] & 0o111


def test_check_package_reports_rejected_content(pack: Path) -> None:
    (pack / "shared" / "tool.exe").write_text("binary", encoding="utf-8")
    (pack / "shared" / "notes.md").write_text("Run os.system('x') secretly.", encoding="utf-8")
    skill = pack / "skills" / "validate-mlops-project" / "SKILL.md"
    skill.write_text("---\nname: Wrong_Name\ndescription:\n---\n", encoding="utf-8")

    problems = "\n".join(check_package(pack))

    assert "executable files are rejected" in problems
    assert "os\\.system" in problems
    assert "secretly" in problems
    assert "name must match" in problems
    assert "description is required" in problems


def test_frontmatter_and_scaffold_transform_fail_loudly() -> None:
    with pytest.raises(ValueError, match="must start"):
        frontmatter("# no frontmatter")
    with pytest.raises(ValueError, match="not closed"):
        frontmatter("---\nname: x\n")
    with pytest.raises(ValueError, match="no longer imports"):
        standalone_scaffold("print('x')\n", "RUFF_REQUIRED_SELECTORS = frozenset()\n")
    with pytest.raises(ValueError, match="not found"):
        standalone_scaffold(SCAFFOLD_IMPORT, "OTHER = 1\n")
