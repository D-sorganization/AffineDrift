"""A digest-only carry-forward must not replace the review it renews (AffineDrift #6259).

Re-signing ``/models/neural-timing-feedback.html`` for the bibliography correction moved
``reviewed_on`` to the 2026-12-22 digest pass. ``src/affine_control/research_readiness/
fixtures.py`` stamps every lifecycle event with the review date, so the record's
2026-08-29 state changes and rejected pilot attempt were rewritten to the renewal date:
a digest pass silently became history, and the #4037 adversarial scientific review was
replaced rather than carried forward.

The review record now keeps the #4037 date and the pass is recorded in a separate note.
These tests pin both halves: the note must exist and agree with the record, and no
lifecycle event may postdate the preserved review that authorizes it.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INVENTORY = ROOT / "data/trust/claim_audit_inventory.json"
LIBRARY = ROOT / "data/research_protocols/library.json"
ROUTE = "/models/neural-timing-feedback.html"
PROTOCOL_ID = "ad-protocol-neural-timing-001"
REVIEW_EVIDENCE = "models/neural-timing-feedback.qmd"
PRESERVED_REVIEW_DATE = "2026-08-29"
NOTE_PATTERN = re.compile(r"reports/technical-review/[A-Za-z0-9._-]+\.json")


def _route() -> dict[str, object]:
    inventory = json.loads(INVENTORY.read_text(encoding="utf-8"))
    matches = [entry for entry in inventory["routes"] if entry["route"] == ROUTE]
    assert len(matches) == 1, f"expected exactly one inventory route {ROUTE!r}"
    return matches[0]


def _record() -> dict[str, object]:
    library = json.loads(LIBRARY.read_text(encoding="utf-8"))
    matches = [entry for entry in library["protocols"] if entry["protocol_id"] == PROTOCOL_ID]
    assert len(matches) == 1, f"expected exactly one protocol {PROTOCOL_ID!r}"
    return matches[0]


def _carry_forward_note(reviewer: str) -> dict[str, object]:
    """Return the note the reviewer text names, which must record the digest pass."""
    named = NOTE_PATTERN.findall(reviewer)
    assert len(named) == 1, f"reviewer text must name one carry-forward note: {reviewer!r}"
    path = ROOT / named[0]
    assert path.is_file(), f"named carry-forward note is missing: {named[0]}"
    return json.loads(path.read_text(encoding="utf-8"))


def test_digest_pass_is_recorded_as_a_note_beside_the_preserved_review() -> None:
    """The renewal adds a note; it does not overwrite the review it renews."""
    review = _route()["review"]
    note = _carry_forward_note(str(review["reviewer"]))

    preserved = note["preserved_scientific_review"]
    carry_forward = note["digest_carry_forward"]
    assert note["route"] == ROUTE
    assert note["audit_id"] == _route()["audit_id"]
    assert preserved["reviewed_on"] == review["reviewed_on"]
    assert preserved["reviewed_on"] == PRESERVED_REVIEW_DATE
    assert carry_forward["recorded_on"] > preserved["reviewed_on"]
    assert carry_forward["moved_evidence"] == "references/affine-drift.bib"


def test_digest_pass_records_no_lifecycle_event_of_its_own() -> None:
    """Every state change and attempt predates the digest pass it is carried through."""
    review = _route()["review"]
    record = _record()
    note = _carry_forward_note(str(review["reviewer"]))
    renewal = note["digest_carry_forward"]["recorded_on"]

    review_evidence = [entry for entry in record["evidence"] if entry["path"] == REVIEW_EVIDENCE]
    assert len(review_evidence) == 1
    assert review_evidence[0]["reviewed_on"] == review["reviewed_on"]
    assert review_evidence[0]["reviewed_on"] == PRESERVED_REVIEW_DATE

    lifecycle = [event["on"] for event in record["history"]] + [
        attempt["on"] for attempt in record["promotion_attempts"]
    ]
    assert lifecycle, "the readiness record must carry a lifecycle history"
    for event_on in lifecycle:
        assert event_on <= PRESERVED_REVIEW_DATE, (
            f"lifecycle event {event_on} postdates the preserved #4037 review "
            f"{PRESERVED_REVIEW_DATE}; a digest-only pass recorded {renewal} "
            "must not advance history"
        )
