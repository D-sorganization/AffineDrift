"""impact-optimality-and-model-limits.qmd: Tools claims verified at dcd4b2ae (#5601, ball)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PAGE = ROOT / "articles/impact-optimality-and-model-limits.qmd"
PIN = "dcd4b2ae9e0e3aa665280efb20769ea2b5d33948"
VERIFIED_TOOLS_NUMBERS = {"issues/4785", "issues/5431", "issues/5523", "pull/5554", "pull/5576"}
VERIFIED_PIN_FILES = (
    "docs/specs/SWING_ACTUATION_AND_REALISM.md",
    "club_equivalence.py",
    "model_adequacy.py",
    "actuation.py",
)


def _text() -> str:
    return PAGE.read_text(encoding="utf-8")


@pytest.mark.unit
def test_every_tools_issue_or_pull_link_was_opened_and_checked() -> None:
    found = set(re.findall(r"D-sorganization/Tools/((?:issues|pull)/\d+)", _text()))
    assert found == VERIFIED_TOOLS_NUMBERS


@pytest.mark.unit
def test_every_tools_blob_link_stays_on_the_pin_and_names_a_checked_file() -> None:
    text = _text()
    blobs = re.findall(r"D-sorganization/Tools/blob/([0-9a-f]{7,40})/(\S+?)\)", text)
    assert blobs
    for sha, path in blobs:
        assert sha == PIN
        assert path.endswith(VERIFIED_PIN_FILES), path


@pytest.mark.unit
def test_issue_5523_is_reported_as_completed_by_pull_5576_not_as_open_tracking() -> None:
    text = _text()
    assert "is tracked in" not in text
    assert "pull/5576" in text
    assert "completed" in text


@pytest.mark.unit
def test_re_run_notes_rows_that_did_not_reproduce() -> None:
    text = _text()
    for marker in ("0.320 kg", "weak-brake", "184"):
        assert marker in text, marker
    assert "did not reproduce" in text


@pytest.mark.unit
def test_preset_changes_are_labelled_expected_not_measured() -> None:
    text = _text()
    assert "Expected GUI-preset impact" in text or "expected GUI-preset impact" in text
