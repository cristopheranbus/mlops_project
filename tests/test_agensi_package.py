"""Tests for the Agensi skill pack built from the canonical skill."""

from __future__ import annotations

import shutil
import subprocess
import sys
import zipfile
from typing import TYPE_CHECKING

import pytest
import yaml

from tools.build_agensi_package import (
    EXCLUDED_REFERENCES,
    SCAFFOLD_IMPORT,
    build_pack,
    check_package,
    frontmatter,
    project_version,
    standalone_scaffold,
    write_zip,
)

if TYPE_CHECKING:
    from pathlib import Path

EXPECTED_SKILLS = ("create-mlops-project", "scaffold-mlops-baseline", "validate-mlops-project")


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
    validator = isolated / "validator.py"
    shutil.copyfile(pack / "skills/scaffold-mlops-baseline/scripts/scaffold_project.py", scaffold)
    shutil.copyfile(pack / "shared/scripts/validate_project.py", validator)
    project = tmp_path / "generated"

    created = subprocess.run(  # noqa: S603
        [sys.executable, "-I", str(scaffold), str(project), "--name", "demo", "--skip-lock"],
        capture_output=True,
        text=True,
        check=False,
        cwd=isolated,
    )
    validated = subprocess.run(  # noqa: S603
        [sys.executable, "-I", str(validator), str(project), "--profile", "auto"],
        capture_output=True,
        text=True,
        check=False,
        cwd=isolated,
    )

    assert created.returncode == 0, created.stderr
    assert validated.returncode == 0, validated.stdout
    assert "Result: 0 error(s)" in validated.stdout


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
    assert modes["shared/scripts/validate_project.py"] & 0o111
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
