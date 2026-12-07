"""#6008's lock floors must carry a fragment that clears the SPEC freshness gate.

``scripts/ci/check_spec_freshness.py`` treats ``tests/`` as a source path, so
adding ``tests/test_docker_lock_security_floor.py`` fails the "Verify SPEC.md
freshness" check unless the same pull request also carries a valid
``changes/<issue>-<slug>.md`` fragment. These tests pin that contract for the
docker-lock advisory floors and guard every tracked fragment against a
formatter rewrite (prettier runs on ``changes/*.md``).
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

from shared_scripts.changes_fragment import find_fragments, validate_fragment_file

pytestmark = [pytest.mark.unit, pytest.mark.headless_safe]

ROOT = Path(__file__).resolve().parents[3]
FRAGMENT_REL = "changes/6008-docker-lock-pip-audit-high-critical.md"
FRAGMENT = ROOT / FRAGMENT_REL
SOURCE_PATHS = ["requirements-docker.lock", "tests/test_docker_lock_security_floor.py"]


def _load_freshness() -> ModuleType:
    script = ROOT / "scripts" / "ci" / "check_spec_freshness.py"
    spec = importlib.util.spec_from_file_location("check_spec_freshness", script)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def freshness() -> ModuleType:
    return _load_freshness()


def test_every_tracked_change_fragment_validates() -> None:
    for path in find_fragments(ROOT):
        assert validate_fragment_file(path) == [], path


def test_docker_lock_fragment_is_valid_or_already_collated() -> None:
    if not FRAGMENT.exists():
        # collate-changes.yml folds the fragment into the SPEC.md change log
        # and deletes it after merge, so the row is what remains on main.
        assert "| #6008 |" in (ROOT / "SPEC.md").read_text(encoding="utf-8")
        return
    assert validate_fragment_file(FRAGMENT) == []


def test_source_change_plus_fragment_keeps_spec_fresh(freshness: ModuleType) -> None:
    if not FRAGMENT.exists():
        pytest.skip("fragment already collated into SPEC.md")
    outputs = freshness.decide([*SOURCE_PATHS, FRAGMENT_REL], ROOT)
    assert outputs["source_changed"] is True
    assert outputs["fragment_valid"] is True
    assert outputs["needs_update"] is False
