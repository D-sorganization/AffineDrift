from __future__ import annotations

import ast
import copy
import math
from pathlib import Path

import pytest

from src.alpha_war.unowned_obligations_audit import (
    ClearanceCountError,
    GapRegistryError,
    HoldOrOverlapError,
    InvalidDestinationChildError,
    NumericContractError,
    UnauthorizedDispositionError,
    UnownedObligationsContractError,
    audit_unowned_obligations,
    validate_pr_trailer_refs_only,
)


def _gap(key: str, origin: int, destination: int, **overrides: object) -> dict[str, object]:
    gap: dict[str, object] = {
        "gap_key": key,
        "origin_issue": origin,
        "disposition": "rehomed_5395",
        "destination_issue": destination,
        "clearance_item_count": 0,
        "clearance_ids": [],
        "owner_signoff_required": False,
        "hold_rationale": "",
    }
    gap.update(overrides)
    return gap


def _valid_payload() -> dict[str, object]:
    gaps = [
        _gap("steelman_check", 5365, 5397),
        _gap(
            "lay_reader_check",
            5369,
            5369,
            disposition="v0_hold",
            hold_rationale="Owner ruling pending",
        ),
        _gap("fig_11_replot", 5368, 5400),
        _gap("figure_5_1_mixed_evidence", 5368, 5396),
        _gap(
            "owner_clearance_items",
            5366,
            5403,
            clearance_item_count=4,
            clearance_ids=["CLR-01", "CLR-02", "CLR-03", "CLR-04"],
            owner_signoff_required=True,
        ),
    ]
    paths = [
        "src/alpha_war/unowned_obligations_audit.py",
        "tests/unit/test_alpha_war_unowned_obligations_5371.py",
        "changes/5371-unowned-obligations-audit.md",
    ]
    return {
        "epic_v0": 5371,
        "epic_v1": 5395,
        "publication_gate_locked": True,
        "locked_gate_ids": [5327, 5403, 5977],
        "diff_changed_lines": 310,
        "evidence_age_days": 15.0,
        "changed_paths": paths,
        "gaps": gaps,
    }


def test_valid_reframing_audit_report() -> None:
    payload = _valid_payload()
    snap = copy.deepcopy(payload)
    report = audit_unowned_obligations(payload, max_evidence_age_days=30.0)
    assert payload == snap
    assert (report.ok, report.rehomed_count, report.v0_hold_count) == (True, 4, 1)
    assert (report.owner_clearance_count, report.epic_5371_closeable) == (4, False)


def test_rejects_bad_disposition_destination_and_forged_record() -> None:
    for bad in ["done", "superseded", "CLOSED", ""]:
        payload = _valid_payload()
        payload["gaps"][0]["disposition"] = bad  # type: ignore[index]
        with pytest.raises(UnauthorizedDispositionError):
            audit_unowned_obligations(payload)
    for bad_dest in [5398, 5399, 5401, 5402, 5395, True]:
        payload = _valid_payload()
        payload["gaps"][0]["destination_issue"] = bad_dest  # type: ignore[index]
        with pytest.raises((InvalidDestinationChildError, NumericContractError)):
            audit_unowned_obligations(payload)
    forged = _valid_payload()
    forged["gaps"][0]["destination_issue"] = 5371  # type: ignore[index]
    with pytest.raises(InvalidDestinationChildError):
        audit_unowned_obligations(forged)
    dup = _valid_payload()
    dup["gaps"][1]["gap_key"] = "steelman_check"  # type: ignore[index]
    with pytest.raises(GapRegistryError):
        audit_unowned_obligations(dup)
    missing = _valid_payload()
    missing["gaps"] = missing["gaps"][:-1]  # type: ignore[index]
    with pytest.raises(GapRegistryError):
        audit_unowned_obligations(missing)
    wrong = _valid_payload()
    wrong["gaps"][2]["origin_issue"] = 5365  # type: ignore[index]
    with pytest.raises(GapRegistryError):
        audit_unowned_obligations(wrong)


def test_enforces_exact_four_owner_clearance_items() -> None:
    cases = [
        (3, ["CLR-01", "CLR-02", "CLR-03"]),
        (5, ["CLR-01", "CLR-02", "CLR-03", "CLR-04", "CLR-05"]),
        (4, ["CLR-01", "CLR-01", "CLR-03", "CLR-04"]),
        (True, ["CLR-01", "CLR-02", "CLR-03", "CLR-04"]),
    ]
    for count, ids in cases:
        payload = _valid_payload()
        payload["gaps"][4]["clearance_item_count"] = count  # type: ignore[index]
        payload["gaps"][4]["clearance_ids"] = ids  # type: ignore[index]
        with pytest.raises((ClearanceCountError, NumericContractError)):
            audit_unowned_obligations(payload)


def test_rejects_bad_numeric_fields() -> None:
    for bad_age in [True, False, math.nan, math.inf, -math.inf, -0.0, -1.0, 45.0, "15.0", None]:
        payload = _valid_payload()
        payload["evidence_age_days"] = bad_age
        with pytest.raises(NumericContractError):
            audit_unowned_obligations(payload, max_evidence_age_days=30.0)
    for bad_lines in [True, -1, 400, 450, 12.5, "200"]:
        payload = _valid_payload()
        payload["diff_changed_lines"] = bad_lines
        with pytest.raises(NumericContractError):
            audit_unowned_obligations(payload)


def test_quarantines_held_paths_and_trailer_rules() -> None:
    forbidden = [
        "research/alpha-war/CLEARANCE_PENDING.md",
        "src/alpha_war/quarto_unpublished.py",
        "tests/runtime/test_alpha_war_quarto_unpublished_5370.py",
        "changes/5370-add-alpha-war-quarto-unpublished-render.md",
        "src/tools/alpha_war_closure_matrix.py",
        "_quarto.yml",
    ]
    for path in forbidden:
        payload = _valid_payload()
        payload["changed_paths"] = [path]
        with pytest.raises(HoldOrOverlapError):
            audit_unowned_obligations(payload)
    validate_pr_trailer_refs_only("Refs #5371\nRefs #5395\n")
    with pytest.raises(UnownedObligationsContractError):
        validate_pr_trailer_refs_only("Closes #5371\n")
    module_path = Path(__file__).resolve().parents[2] / "src/alpha_war/unowned_obligations_audit.py"
    tree = ast.parse(module_path.read_text(encoding="utf-8"))
    assert not any(isinstance(n, ast.Assert) for n in ast.walk(tree))


def test_trailer_guard_rejects_all_gitea_auto_close_spellings() -> None:
    for body in [
        "Fixed #5371",
        "Resolved #5371",
        "Close #5371",
        "Closes: #5371",
        "Fix #5371",
        "fixes #5371",
        "closed #5371",
        "resolves #5371",
        "fix: #5371",
        "Refs #5371\nClosed #5371",
    ]:
        with pytest.raises(UnownedObligationsContractError):
            validate_pr_trailer_refs_only(body)
    for body in ["refs #5371", "REFS #5371", "Ref: #5371", "refs: #5371"]:
        validate_pr_trailer_refs_only(body)
    for bad in [None, 5371, True, ["Refs #5371"]]:
        with pytest.raises((UnownedObligationsContractError, TypeError)):
            validate_pr_trailer_refs_only(bad)  # type: ignore[arg-type]


def test_quarantine_rejects_adversarial_spellings() -> None:
    escapes = [
        "./src/alpha_war/quarto_unpublished.py",
        "src/alpha_war/./quarto_unpublished.py",
        "src/alpha_war/QUARTO_UNPUBLISHED.PY",
        "SRC/alpha_war/quarto_unpublished.py",
        "src\\alpha_war\\QUARTO_UNPUBLISHED.PY",
        "_QUARTO.yml",
        "./_quarto.yml",
        "research/Alpha-War/CLEARANCE_PENDING.md",
        "RESEARCH/ALPHA-WAR/x.md",
        "C:/repo/research/alpha-war/x.md",
        "research/alpha-war",
        "changes/5370-add-alpha-war-quarto-unpublished-render.MD",
        "src/alpha_war/quarto_unpublished.py ",
        " src/alpha_war/quarto_unpublished.py",
        "src/alpha_war//quarto_unpublished.py",
        "src/alpha_war/../alpha_war/quarto_unpublished.py",
    ]
    for path in escapes:
        payload = _valid_payload()
        payload["changed_paths"] = [path]
        with pytest.raises(HoldOrOverlapError):
            audit_unowned_obligations(payload)


def test_rejects_bool_nan_inf_and_wrong_types_in_numeric_slots() -> None:
    for field, bad in [
        ("epic_v0", True),
        ("epic_v0", 5371.0),
        ("epic_v1", math.nan),
        ("epic_v1", math.inf),
        ("diff_changed_lines", False),
        ("evidence_age_days", "15"),
    ]:
        payload = _valid_payload()
        payload[field] = bad
        with pytest.raises(NumericContractError):
            audit_unowned_obligations(payload)
    payload = _valid_payload()
    payload["locked_gate_ids"] = [5327, 5403, True]
    with pytest.raises(HoldOrOverlapError):
        audit_unowned_obligations(payload)
    payload = _valid_payload()
    payload["gaps"][0]["origin_issue"] = math.nan  # type: ignore[index]
    with pytest.raises((GapRegistryError, NumericContractError)):
        audit_unowned_obligations(payload)
