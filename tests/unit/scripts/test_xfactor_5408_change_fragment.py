"""The #5408 X-factor slice must carry a fragment that clears the SPEC freshness gate.

``scripts/ci/check_spec_freshness.py`` treats ``src/`` and ``tests/`` as source
paths, so PR #6215 fails the "Verify SPEC.md freshness" check unless the same
pull request also ships a valid ``changes/<issue>-<slug>.md`` fragment. These
tests pin that contract for the X-factor / kinematic-sequence slice.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

from shared_scripts.changes_fragment import find_fragments, validate_fragment_file

pytestmark = [pytest.mark.unit, pytest.mark.headless_safe]

ROOT = Path(__file__).resolve().parents[3]
FRAGMENT_REL = "changes/5408-xfactor-variants-and-kinematic-sequence.md"
FRAGMENT = ROOT / FRAGMENT_REL
SOURCE_PATHS = [
    "src/tools/xfactor_kinematic_sequence_5408.py",
    "tests/test_xfactor_kinematic_sequence_5408.py",
]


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


def test_xfactor_fragment_is_valid_or_already_collated() -> None:
    if not FRAGMENT.exists():
        # collate-changes.yml folds the fragment into the SPEC.md change log
        # and deletes it after merge, so the row is what remains on main.
        assert "| #6215 |" in (ROOT / "SPEC.md").read_text(encoding="utf-8")
        return
    assert validate_fragment_file(FRAGMENT) == []


def test_source_change_plus_fragment_keeps_spec_fresh(freshness: ModuleType) -> None:
    if not FRAGMENT.exists():
        pytest.skip("fragment already collated into SPEC.md")
    outputs = freshness.decide([*SOURCE_PATHS, FRAGMENT_REL], ROOT)
    assert outputs["source_changed"] is True
    assert outputs["fragment_valid"] is True
    assert outputs["needs_update"] is False


def test_newest_change_fragment_still_validates() -> None:
    """Guard every tracked fragment, including the one this slice adds."""
    for path in find_fragments(ROOT):
        assert validate_fragment_file(path) == [], path
