"""Citation parity between the bibliography sources and the published JSON (#6253, AD-L-04).

``data/bibliography.json`` is the record readers see; ``data/bibliography.yaml``
plus the article bibliographies are the sources the generator reads.  A build that
regenerates from a source declaring a different title, year, venue or locator
publishes a different work under the same id, so both sides must agree on every
citation field.  The check is offline; CrossRef agreement is out of its scope.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

from scripts import generate_bibliography_data

REPO_ROOT = Path(__file__).resolve().parent.parent
BIB_JSON = REPO_ROOT / "data" / "bibliography.json"
GENERATOR = REPO_ROOT / "scripts" / "generate_bibliography_data.py"
CITATION_FIELDS = (
    "title",
    "year",
    "type",
    "venue",
    "volume",
    "number",
    "pages",
    "edition",
    "doi",
    "url",
    "eprint",
    "archive_prefix",
    "note",
)


@pytest.mark.parametrize("field", CITATION_FIELDS)
def test_sources_reproduce_every_published_citation_field(field: str) -> None:
    """Regenerating must not change what a published record cites."""
    published = {entry["id"]: entry for entry in json.loads(BIB_JSON.read_text(encoding="utf-8"))}
    generated = generate_bibliography_data.build_references()
    shared = sorted(set(generated) & set(published))
    assert shared, "the sources and the published bibliography share no record"
    mismatches = [
        f"[{key}] {field}: published={published[key].get(field)!r} "
        f"sources={generated[key].get(field)!r}"
        for key in shared
        if generated[key].get(field) != published[key].get(field)
    ]
    assert not mismatches, "\n".join(mismatches)


def test_check_citations_flag_passes_on_this_repository() -> None:
    """The gate must be runnable and green here."""
    result = subprocess.run(
        [sys.executable, str(GENERATOR), "--check-citations"],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize(
    ("source", "published"),
    [
        ({"year": 2014}, {"year": 1999}),
        ({}, {"doi": "10.1119/1.19354"}),
        ({"doi": "10.1119/1.19354"}, {}),
    ],
)
def test_check_citations_fails_on_a_divergent_record(
    source: dict[str, object],
    published: dict[str, object],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A changed value, or a value only one side declares, fails the gate."""
    published_path = tmp_path / "bibliography.json"
    published_path.write_text(json.dumps([{"id": "k", **published}]), encoding="utf-8")
    monkeypatch.setattr(
        generate_bibliography_data, "build_references", lambda: {"k": {"id": "k", **source}}
    )
    assert generate_bibliography_data.check_citations(published_path) == 1
