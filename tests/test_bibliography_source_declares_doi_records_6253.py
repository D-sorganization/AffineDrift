"""Published records with a DOI must be declared in a bibliography source (#6253, AD-L-04).

The author- and citation-parity gates compare only the ids both sides declare. A
record typed straight into ``data/bibliography.json`` is invisible to them, and
``scripts/generate_bibliography_data.py`` drops it from the generated page data.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from scripts import generate_bibliography_data

REPO_ROOT = Path(__file__).resolve().parent.parent
PUBLISHED = REPO_ROOT / "data" / "bibliography.json"

# Still published without a source. This set may only shrink: declaring one of these
# records fails the test until its id is removed here, and no other id is excused.
PENDING_IDS = frozenset(
    {
        "cole2010generalizing",
        "collins2015tripod",
        "featherstone2010guide6d",
        "gebru2021datasheets",
        "mcnally2018shaftimpact",
        "saeb2017usecase",
        "vancalster2019calibration",
    }
)


def _published_doi_records() -> dict[str, dict[str, Any]]:
    entries = json.loads(PUBLISHED.read_text(encoding="utf-8"))
    return {entry["id"]: entry for entry in entries if entry.get("doi")}


def test_every_published_doi_record_is_declared_in_a_source(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Regenerating the bibliography must not drop a DOI record beyond the pending set."""
    monkeypatch.chdir(REPO_ROOT)
    published = _published_doi_records()
    assert published, "no published record carries a DOI; the check would be vacuous"

    undeclared = set(published) - set(generate_bibliography_data.build_references())

    missing = sorted(undeclared - PENDING_IDS)
    assert not missing, f"{len(missing)} published DOI records have no source: {missing}"
    stale = sorted(PENDING_IDS - undeclared)
    assert not stale, f"no longer undeclared; remove from PENDING_IDS: {stale}"
