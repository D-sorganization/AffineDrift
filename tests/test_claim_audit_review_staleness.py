"""A refreshed digest must not launder the review it invalidated (AffineDrift #6243).

``scripts/regenerate_claim_audit_evidence.py`` recomputes every evidence digest from
the current tree. Before #6243 that rewrite left ``reviewer``/``reviewed_on``/
``review_commit`` untouched and the route still ``reviewed``, so a one-line edit to a
bound page produced a green gate without anybody re-reading it. The refresh now
records ``review_state: "stale"`` on a signed review whose bytes moved, the inventory
gate fails while that marker is present, and a later ``--check`` run reports it.
"""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest

from scripts.generate_claim_audit_inventory import (
    AuditContractError,
    AuditSources,
    GenerationOptions,
    ReportTargets,
    generate,
    validate_inventory,
)
from scripts.regenerate_claim_audit_evidence import (
    patched_text,
    refresh_inventory,
)
from tests.test_claim_audit_inventory import _fixture as _inventory_fixture

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "schemas/claim-audit-inventory-v1.schema.json"
REVIEW_DIMENSIONS = ["evidence", "uncertainty", "falsifiers", "audience_framing"]
REVIEW = {
    "dimensions": REVIEW_DIMENSIONS,
    "evidence_paths": ["tests/claim_evidence.txt"],
    "review_commit": "524c28926f364631ed06b15be9c6fdf440acce64",
    "reviewed_on": "2026-08-28",
    "reviewer": "protected review",
    "source_path": "tests/claim_evidence.txt",
}


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def refresh_inventory_review(tmp_path: Path, review: dict[str, object]) -> int:
    """Refresh a single review record through the real inventory refresh path."""
    return refresh_inventory({"routes": [{"route": "/", "review": review}]}, tmp_path)


def _signed_review(tmp_path: Path) -> dict[str, object]:
    """Return one signed review holder bound to a real file under ``tmp_path``."""
    evidence = tmp_path / "tests/claim_evidence.txt"
    evidence.parent.mkdir(parents=True, exist_ok=True)
    evidence.write_text("def test_claim():\n    assert 2 + 2 == 4\n", encoding="utf-8")
    review: dict[str, object] = copy.deepcopy(REVIEW)
    review["evidence_sha256"] = {"tests/claim_evidence.txt": _sha256(evidence)}
    return review


def test_unchanged_evidence_keeps_the_review_current(tmp_path: Path) -> None:
    review = _signed_review(tmp_path)

    changed = refresh_inventory_review(tmp_path, review)

    assert changed == 0
    assert "review_state" not in review


def test_changed_evidence_marks_the_review_stale_and_keeps_its_signature(
    tmp_path: Path,
) -> None:
    review = _signed_review(tmp_path)
    before = copy.deepcopy(review)
    (tmp_path / "tests/claim_evidence.txt").write_text(
        "def test_claim():\n    assert 2 + 2 == 5  # would fail if anyone ran it\n",
        encoding="utf-8",
    )

    changed = refresh_inventory_review(tmp_path, review)

    assert changed == 1
    assert review["evidence_sha256"] != before["evidence_sha256"]
    for field in ("reviewer", "reviewed_on", "review_commit"):
        assert review[field] == before[field]
    assert review["review_state"] == "stale"


def test_refreshing_again_never_clears_a_stale_review(tmp_path: Path) -> None:
    review = _signed_review(tmp_path)
    (tmp_path / "tests/claim_evidence.txt").write_text("changed once\n", encoding="utf-8")
    refresh_inventory_review(tmp_path, review)
    assert review["review_state"] == "stale"

    assert refresh_inventory_review(tmp_path, review) == 0
    assert review["review_state"] == "stale"


def test_findings_without_a_review_signature_are_not_marked_stale(tmp_path: Path) -> None:
    evidence = tmp_path / "tests/finding_evidence.txt"
    evidence.parent.mkdir(parents=True, exist_ok=True)
    evidence.write_text("corrected\n", encoding="utf-8")
    finding: dict[str, object] = {
        "evidence_paths": ["tests/finding_evidence.txt"],
        "evidence_sha256": {"tests/finding_evidence.txt": _sha256(evidence)},
        "verification_commit": "524c28926f364631ed06b15be9c6fdf440acce64",
    }
    evidence.write_text("corrected again\n", encoding="utf-8")

    changed = refresh_inventory({"routes": [{"route": "/", "findings": [finding]}]}, tmp_path)

    assert changed == 1
    assert "review_state" not in finding


def test_ledger_rewrite_writes_the_stale_marker(tmp_path: Path) -> None:
    review = _signed_review(tmp_path)
    document: dict[str, object] = {"routes": [{"route": "/", "review": review}]}
    original = json.dumps(document, indent=2, ensure_ascii=False, sort_keys=True) + "\n"
    before = copy.deepcopy(document)
    (tmp_path / "tests/claim_evidence.txt").write_text("edited\n", encoding="utf-8")

    refresh_inventory(document, tmp_path)
    text = patched_text(original, before, document)

    written = json.loads(text)
    assert written == document
    assert written["routes"][0]["review"]["review_state"] == "stale"


def test_inventory_gate_fails_while_a_review_is_stale(tmp_path: Path) -> None:
    inventory, _, claims_path, ledger_path = _inventory_fixture(tmp_path)
    sources = AuditSources(SCHEMA, claims_path, ledger_path, tmp_path)
    validate_inventory(inventory, sources)

    stale = copy.deepcopy(inventory)
    reviewed = next(
        record for record in stale["routes"] if record["route"] == "/articles/superposition.html"
    )
    reviewed["review"]["review_state"] = "stale"
    inventory_path = tmp_path / "stale_inventory.json"
    inventory_path.write_text(json.dumps(stale, indent=2, sort_keys=True), encoding="utf-8")

    with pytest.raises(AuditContractError, match="stale"):
        validate_inventory(stale, sources)
    with pytest.raises(AuditContractError, match="stale"):
        generate(
            inventory_path,
            sources,
            ReportTargets(tmp_path / "report.json", tmp_path / "report.md"),
            GenerationOptions(check=True),
        )
