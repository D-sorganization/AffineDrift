"""Provenance disclosure for the shot-pattern asset manifest (AffineDrift#5601, `ball` F7).

Verified 2026-12-16 against D-sorganization/UpstreamDrift: commit f3e83ea8 does not resolve,
and none of the nine ``source_path`` files exist at the published study commit d56e3709 or on
``main`` (``presentation_v2`` holds PDFs, not the copied PNGs; ``refinement_v3`` has no
``shot_pattern_analysis.pdf``). The manifest must say so instead of implying the paths resolve.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "articles/shot_pattern_analysis/asset_manifest.json"
PUBLISHED_STUDY_COMMIT = "d56e3709e65a01f70dbd1a8db86856a160a8559d"


def _manifest() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


@pytest.mark.unit
def test_study_source_commit_is_disclosed_as_not_publicly_reachable() -> None:
    manifest = _manifest()
    notes = {n["commit"]: n for n in manifest["lineage_notes"]}
    note = notes.get(manifest["study_source_commit"])
    assert note is not None, "study_source_commit has no lineage note"
    text = note["note"].lower()
    assert "not publicly reachable" in text or "does not resolve" in text


@pytest.mark.unit
def test_manifest_states_source_paths_are_absent_at_the_published_commit() -> None:
    manifest = _manifest()
    notes = {n["commit"]: n for n in manifest["lineage_notes"]}
    note = notes.get(PUBLISHED_STUDY_COMMIT)
    assert note is not None, "published study commit has no lineage note"
    text = note["note"].lower()
    assert "source_path" in text and "not present" in text
    assert "sha256" in text, "the note must say the copied bytes are identified by sha256 alone"


@pytest.mark.unit
def test_existing_unpushed_lineage_note_is_kept() -> None:
    commits = [n["commit"] for n in _manifest()["lineage_notes"]]
    assert "e2c3b22c93da1ffc3e5001fd9468a7c6ff4ea429" in commits
