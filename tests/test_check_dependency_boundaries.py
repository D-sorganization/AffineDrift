"""Tests for dependency boundary checks."""

from pathlib import Path

from scripts.check_dependency_boundaries import check_rules

REPO_ROOT = Path(__file__).resolve().parents[1]


def test_repo_packages_honour_their_own_boundaries() -> None:
    """Regression for PR #6162: src/affine_control must never import src/tools.

    The CI Static checks lane failed on two such imports in the new forced
    variational module; this pins the whole repo against a repeat breach.
    """
    assert check_rules(REPO_ROOT) == []


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_check_rules_passes_for_allowed_imports(tmp_path: Path) -> None:
    _write(
        tmp_path / "config/dependency_boundaries.json",
        """
        {
          "python_root": "src",
          "rules": [{"source_prefix": "src.core", "forbidden_prefixes": ["src.tools"]}],
          "exclude_substrings": []
        }
        """,
    )
    _write(tmp_path / "src/core/example.py", "from src.affine_control.ddp import DDPSolver\n")
    assert check_rules(tmp_path) == []


def test_check_rules_flags_forbidden_import(tmp_path: Path) -> None:
    _write(
        tmp_path / "config/dependency_boundaries.json",
        """
        {
          "python_root": "src",
          "rules": [{"source_prefix": "src.core", "forbidden_prefixes": ["src.tools"]}],
          "exclude_substrings": []
        }
        """,
    )
    _write(
        tmp_path / "src/core/example.py",
        "from src.tools.update_navigation import update_navigation\n",
    )

    violations = check_rules(tmp_path)
    assert len(violations) == 1
    assert "must not import" in violations[0]
