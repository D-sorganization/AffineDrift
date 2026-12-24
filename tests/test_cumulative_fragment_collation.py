"""Pending fragments must collate one after another into one ledger (#6298)."""

import shutil
from datetime import date
from pathlib import Path

import pytest

from shared_scripts.changes_fragment import FragmentError, collate, find_fragments

pytestmark = [pytest.mark.integration, pytest.mark.headless_safe]
ROOT = Path(__file__).resolve().parents[1]
DEVLOG = Path("docs/development/DEVELOPMENT_LOG.md")


def test_pending_fragments_collate_cumulatively(tmp_path: Path) -> None:
    """Mirror collate-changes.yml: each fragment sees the entries written by earlier ones."""
    (tmp_path / "changes").mkdir()
    (tmp_path / DEVLOG).parent.mkdir(parents=True)
    shutil.copy(ROOT / DEVLOG, tmp_path / DEVLOG)
    shutil.copy(ROOT / "SPEC.md", tmp_path / "SPEC.md")

    refused = []
    for source in find_fragments(ROOT):
        target = Path(shutil.copy(source, tmp_path / "changes" / source.name))
        try:
            collate(tmp_path, [target], pr=9999, today=date(2026, 12, 23), sha="a" * 40)
        except FragmentError as exc:
            refused.append(f"{source.name}: {exc}")
            target.unlink()

    assert refused == []
