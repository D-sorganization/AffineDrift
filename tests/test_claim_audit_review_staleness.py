"""Refreshing evidence digests must invalidate the review they were pinned by (#6243)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from scripts import regenerate_claim_audit_evidence as regen
from scripts.claim_audit_evidence import evidence_digests
from scripts.claim_audit_ids import stable_audit_id

ROUTE = "/articles/example.html"
SOURCE = "articles/example.qmd"
BOUND_TEST = "tests/test_bound.py"


@pytest.fixture
def ledger(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Point the regenerator at a one-route ledger whose review pins two files."""
    for relative, text in {
        SOURCE: "# Example\n",
        BOUND_TEST: "def test_claim() -> None:\n    assert 2 + 2 == 4\n",
        "claims.json": '{"pages": []}',
        "critiques.json": '{"critiques": []}',
        "site.json": '{"routes": []}',
        "book.json": '{"routes": []}',
        "atlas.json": '{"authorities": {}}',
    }.items():
        path = tmp_path / relative
        path.parent.mkdir(exist_ok=True)
        path.write_text(text, encoding="utf-8")
    paths = [SOURCE, BOUND_TEST]
    review = {
        "dimensions": ["evidence", "uncertainty", "falsifiers", "audience_framing"],
        "evidence_paths": paths,
        "evidence_sha256": evidence_digests(tmp_path, paths),
        "review_commit": "a" * 40,
        "reviewed_on": "2026-08-29",
        "reviewer": "protected review",
        "source_path": SOURCE,
    }
    route = {
        "audit_id": stable_audit_id(ROUTE),
        "claim_ids": [],
        "critique_ids": [],
        "findings": [],
        "review": review,
        "route": ROUTE,
        "status": "reviewed",
    }
    inventory = tmp_path / "inventory.json"
    _write(
        inventory,
        {
            "claim_registry": "data/trust/claim_registry.json",
            "critique_ledger": "data/trust/claim_critique_ledger.json",
            "manifest_contract": "affinedrift/public-site-manifest/v1",
            "routes": [route],
            "schema_version": "1.1.0",
        },
    )
    for name, relative in {
        "DEFAULT_AUDIT": "site.json",
        "BOOK_PUBLICATION_AUDIT": "book.json",
        "PROXIMAL_DISTAL_ATLAS": "atlas.json",
        "DEFAULT_INVENTORY": "inventory.json",
        "DEFAULT_CLAIMS": "claims.json",
        "DEFAULT_LEDGER": "critiques.json",
        "DEFAULT_REPORT_JSON": "report.json",
        "DEFAULT_REPORT_MARKDOWN": "report.md",
    }.items():
        monkeypatch.setattr(regen, name, tmp_path / relative)
    # The site audit has its own fixed 13-route scope and is not under test here.
    monkeypatch.setattr(regen, "generate_report", lambda *args, **kwargs: None)
    regen.regenerate(tmp_path)
    assert regen.regenerate(tmp_path, check=True) == []
    return inventory


def _write(path: Path, document: object) -> None:
    text = json.dumps(document, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    path.write_text(text, encoding="utf-8")


def _review(inventory: Path) -> dict[str, object]:
    return json.loads(inventory.read_text(encoding="utf-8"))["routes"][0]["review"]


def _break_bound_test(root: Path) -> None:
    (root / BOUND_TEST).write_text(
        "def test_claim() -> None:\n    assert 2 + 2 == 5\n", encoding="utf-8"
    )


def test_refreshing_a_changed_digest_marks_the_review_stale(ledger: Path) -> None:
    root = ledger.parent
    _break_bound_test(root)
    regen.regenerate(root)

    review = _review(ledger)
    assert review.get("review_state") == "stale"
    assert (review["reviewer"], review["reviewed_on"]) == ("protected review", "2026-08-29")
    # A second refresh has no digest left to change and must not launder the marker.
    regen.regenerate(root)
    assert _review(ledger).get("review_state") == "stale"


def test_check_fails_until_the_route_is_reviewed_again(ledger: Path) -> None:
    root = ledger.parent
    _break_bound_test(root)
    regen.regenerate(root)
    drift = regen.regenerate(root, check=True)
    assert len(drift) == 1 and ROUTE in drift[0] and "stale" in drift[0]

    document = json.loads(ledger.read_text(encoding="utf-8"))
    review = document["routes"][0]["review"]
    review.update(review_commit="b" * 40, reviewed_on="2026-12-21")
    del review["review_state"]
    _write(ledger, document)
    regen.regenerate(root)
    assert regen.regenerate(root, check=True) == []


def test_public_report_does_not_count_a_stale_review_as_reviewed(ledger: Path) -> None:
    root = ledger.parent
    assert "- Reviewed: 1\n- Stale: 0\n" in (root / "report.md").read_text(encoding="utf-8")
    _break_bound_test(root)
    regen.regenerate(root)

    markdown = (root / "report.md").read_text(encoding="utf-8")
    assert "- Reviewed: 0\n- Stale: 1\n" in markdown
    assert f"| `{ROUTE}` | Stale |" in markdown
    report = json.loads((root / "report.json").read_text(encoding="utf-8"))
    assert report["counts"]["reviewed"] == 0
    assert report["stale_review_routes"] == [ROUTE]


def test_first_pin_of_new_evidence_does_not_mark_the_review_stale(ledger: Path) -> None:
    root = ledger.parent
    (root / "tests/test_added.py").write_text("def test_added(): ...\n", encoding="utf-8")
    document = json.loads(ledger.read_text(encoding="utf-8"))
    document["routes"][0]["review"]["evidence_paths"].append("tests/test_added.py")
    _write(ledger, document)
    regen.regenerate(root)

    assert "review_state" not in _review(ledger)
    assert regen.regenerate(root, check=True) == []
