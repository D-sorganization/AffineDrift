"""Contract: the ``seth2018opensim`` author list in references/affine-drift.bib (#6259).

AD-L-04 corrected the published author lists in ``data/bibliography.yaml`` and
``data/bibliography.json``, but ``references/affine-drift.bib`` carries the same
paper as hand-curated citation evidence, so it has to declare the same authors in
the same order. The entry listed sixteen: ``Joy P. Ku`` — the fifteenth of the
seventeen — was missing, which is the defect this file pins.
"""

from __future__ import annotations

import re
from pathlib import Path

from scripts.check_bibliography_cross_file import braced_field

ROOT = Path(__file__).resolve().parents[1]
BIB_PATH = ROOT / "references" / "affine-drift.bib"

# PLOS Computational Biology 14(7):e1006223, in the order the article lists them.
VERIFIED_AUTHORS = (
    "Ajay Seth",
    "Jennifer L. Hicks",
    "Thomas K. Uchida",
    "Ayman Habib",
    "Christopher L. Dembia",
    "James J. Dunne",
    "Carmichael F. Ong",
    "Matthew S. DeMers",
    "Apoorva Rajagopal",
    "Matthew Millard",
    "Samuel R. Hamner",
    "Edith M. Arnold",
    "Jennifer R. Yong",
    "Shrinidhi K. Lakshmikanth",
    "Michael A. Sherman",
    "Joy P. Ku",
    "Scott L. Delp",
)

ENTRY_START = re.compile(r"@article\{seth2018opensim,")


def _entry_body(text: str) -> str:
    """Return the field block of the ``seth2018opensim`` entry."""
    match = ENTRY_START.search(text)
    assert match is not None, "references/affine-drift.bib lost the seth2018opensim entry"
    return text[match.end() : text.index("\n}", match.end())]


def test_entry_declares_the_seventeen_authors_in_published_order() -> None:
    """The entry carries every author the published paper carries, in order."""
    authors = [
        name.strip()
        for name in braced_field(_entry_body(BIB_PATH.read_text("utf-8")), "author").split(" and ")
    ]
    assert authors == list(VERIFIED_AUTHORS)


def test_entry_keeps_the_identifier_of_the_opensim_overview_paper() -> None:
    """Adding an author must not turn the entry into a different paper."""
    body = _entry_body(BIB_PATH.read_text("utf-8"))
    assert braced_field(body, "year") == "2018"
    assert "OpenSim: Simulating musculoskeletal dynamics" in braced_field(body, "title")
