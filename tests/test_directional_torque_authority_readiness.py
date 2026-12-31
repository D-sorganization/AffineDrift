"""End-to-end contracts for the Directional Torque Authority readiness entry (#6401)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from scripts.check_directional_torque_authority_stage1 import main
from src.affine_control.research_readiness import protocol_revision, record_revision
from src.affine_control.research_readiness.files import digest, load_json

ROOT = Path(__file__).resolve().parents[1]
FOLDER = Path("data/research_protocols/directional_torque_authority")


def test_cli_rejects_a_policy_that_disagrees_with_the_readiness_entry(tmp_path: Path) -> None:
    record = load_json(ROOT / FOLDER / "stage1.json")
    record["null_model"]["null_result_policy"] = "Discard all null results."
    changed = tmp_path / "stage1.json"
    changed.write_text(json.dumps(record), encoding="utf-8")
    assert main(["--root", str(ROOT), "--record", str(changed)]) == 1


@pytest.fixture
def readiness_root(tmp_path: Path) -> Path:
    """Exercise the production gate against an isolated copy of the published records."""
    for source in (
        *(ROOT / FOLDER).glob("*.json"),
        ROOT / "schemas/research-protocol-readiness-v1.schema.json",
        ROOT / "data/trust/claim_registry.json",
        ROOT / "data/trust/claim_critique_ledger.json",
        ROOT / "data/trust/claim_audit_inventory.json",
    ):
        target = tmp_path / source.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    return tmp_path


def _check_copy(root: Path) -> int:
    return main(["--root", str(root)])


def test_cli_requires_the_readiness_schema_and_revisions(readiness_root: Path) -> None:
    assert _check_copy(readiness_root) == 0
    path = readiness_root / FOLDER / "readiness.json"
    entry = load_json(path)
    record = entry["protocols"][0]
    record["owner"] = "Changed without updating the record revision"
    path.write_text(json.dumps(entry), encoding="utf-8")
    assert _check_copy(readiness_root) == 1
    record["companion_issue"] = True
    record["record_revision"] = record_revision(record)
    path.write_text(json.dumps(entry), encoding="utf-8")
    assert _check_copy(readiness_root) == 1
    path.write_text("[" * 2000 + "]" * 2000, encoding="utf-8")
    assert _check_copy(readiness_root) == 1
    path.unlink()
    assert _check_copy(readiness_root) == 1


@pytest.mark.parametrize("field", ["exclusion_rules", "workflow_path", "companion_issue"])
def test_cli_rejects_a_different_protocol_even_with_valid_digests(
    readiness_root: Path, field: str
) -> None:
    path = readiness_root / FOLDER / "readiness.json"
    entry = load_json(path)
    record = entry["protocols"][0]
    analysis = record["specification"]["analysis"]
    if field == "companion_issue":
        record[field] = 4033  # An unrelated E1–E8 experiment permitted by the general schema.
    elif field == "workflow_path":
        analysis[field] = "scripts/generate_research_readiness_library.py"
    else:
        analysis[field] = ["contact-switch"]
    record["protocol_revision"] = protocol_revision(record)
    record["record_revision"] = record_revision(record)
    path.write_text(json.dumps(entry), encoding="utf-8")
    assert _check_copy(readiness_root) == 1


def test_cli_rejects_repinning_thresholds_in_stage1_alone(readiness_root: Path) -> None:
    path = readiness_root / FOLDER / "stage1.json"
    band = path.with_name("thresholds.json")
    record, thresholds = load_json(path), load_json(band)
    thresholds["held_out_swing_split"]["seed"] += 1
    band.write_text(json.dumps(thresholds), encoding="utf-8")
    record["pinned_artifacts"][0]["sha256"] = digest(band)
    path.write_text(json.dumps(record), encoding="utf-8")
    assert _check_copy(readiness_root) == 1


def test_cli_reads_the_stage1_record_under_the_requested_root(readiness_root: Path) -> None:
    path = readiness_root / FOLDER / "stage1.json"
    record = load_json(path)
    record["track_issue"] += 1
    path.write_text(json.dumps(record), encoding="utf-8")
    assert _check_copy(readiness_root) == 1
