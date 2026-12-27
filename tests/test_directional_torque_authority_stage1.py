"""Stage-1 preregistration and Stage-2 ancestry contracts for issue #6401."""

from __future__ import annotations

import copy
import json
from dataclasses import replace
from math import inf, nan
from pathlib import Path
from typing import Any

import pytest

from scripts.check_directional_torque_authority_stage1 import main
from src.affine_control.directional_torque_protocol import (
    DigestPin,
    DirectionalTorqueProtocolError,
    Stage1Protocol,
    Stage2NotClearedError,
    dead_zone_verdict,
    load_stage1,
    parse_stage1,
    require_stage2_clearance,
    stage2_blockers,
)
from src.affine_control.research_readiness.files import load_json

ROOT = Path(__file__).resolve().parents[1]
RECORD_PATH = ROOT / "data/research_protocols/directional_torque_authority/stage1.json"
THRESHOLD_PATH = ROOT / "data/research_protocols/directional_torque_authority/thresholds.json"
LATER_REVISION = "a" * 40


def _pairs() -> tuple[dict[str, Any], dict[str, Any]]:
    """Return mutable copies of the two published Stage-1 contracts."""
    record: dict[str, Any] = copy.deepcopy(load_json(RECORD_PATH))
    thresholds: dict[str, Any] = copy.deepcopy(load_json(THRESHOLD_PATH))
    return record, thresholds


def _protocol(**overrides: Any) -> Stage1Protocol:
    record, thresholds = _pairs()
    record.update(overrides)
    return parse_stage1(record, thresholds)


def _tampered(**overrides: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    record, thresholds = _pairs()
    record.update(overrides)
    return record, thresholds


def test_published_stage1_record_is_frozen_at_stage_one() -> None:
    protocol = load_stage1(RECORD_PATH, ROOT)

    assert protocol.protocol_id == "ad-protocol-directional-torque-authority-001"
    assert protocol.stage == 1
    assert protocol.track_issue == 6401
    assert protocol.empirical_status == "unavailable"
    assert protocol.stage2_publication_allowed is False
    assert protocol.real_swing_ud_commits == ()
    assert protocol.null_model.kind == "geometric-moment-arm"
    assert protocol.grouping == "swing"
    assert protocol.exclusions == ("contact-switch", "missing-impact")
    assert [pin.path for pin in protocol.pinned_artifacts] == [
        "data/research_protocols/directional_torque_authority/thresholds.json"
    ]


def test_thresholds_are_digest_pinned_and_tampering_fails_closed() -> None:
    protocol = load_stage1(RECORD_PATH, ROOT)
    pinned = protocol.pinned_artifacts[0]
    assert len(pinned.sha256) == 64

    tampered = replace(protocol, pinned_artifacts=(DigestPin(pinned.path, "0" * 64),))
    with pytest.raises(DirectionalTorqueProtocolError, match="digest mismatch"):
        require_stage2_clearance(tampered, lambda _left, _right: True)

    escaped = replace(protocol, pinned_artifacts=(DigestPin("data/../SPEC.md", "0" * 64),))
    with pytest.raises(DirectionalTorqueProtocolError, match="traversal"):
        require_stage2_clearance(escaped, lambda _left, _right: True)

    ghost = replace(
        protocol, pinned_artifacts=(DigestPin("data/research_protocols/ghost.json", "0" * 64),)
    )
    with pytest.raises(DirectionalTorqueProtocolError, match="Missing"):
        require_stage2_clearance(ghost, lambda _left, _right: True)


@pytest.mark.parametrize("field", ["stage", "track_issue", "minimum_swings"])
@pytest.mark.parametrize("value", [True, inf, nan, "12", None, -1, 1.5])
def test_count_fields_reject_booleans_nonfinite_and_out_of_range(field: str, value: Any) -> None:
    record, thresholds = _pairs()
    target = thresholds["held_out_swing_split"] if field == "minimum_swings" else record
    target[field] = value
    with pytest.raises(DirectionalTorqueProtocolError, match=field):
        parse_stage1(record, thresholds)


@pytest.mark.parametrize("value", [True, False, inf, nan, "0.3", None, 0.0, 1.0, -0.2, 1.4])
def test_held_out_fraction_rejects_non_numeric_and_out_of_range(value: Any) -> None:
    record, thresholds = _pairs()
    thresholds["held_out_swing_split"]["fraction"] = value
    with pytest.raises(DirectionalTorqueProtocolError, match="fraction"):
        parse_stage1(record, thresholds)


@pytest.mark.parametrize("value", [1, 0, "true", None])
def test_publication_claim_must_be_a_real_boolean(value: Any) -> None:
    with pytest.raises(DirectionalTorqueProtocolError, match="stage2_publication_allowed"):
        _protocol(stage2_publication_allowed=value)


def test_declared_vocabulary_and_bands_are_enforced() -> None:
    record, thresholds = _pairs()
    thresholds["dead_zone"]["useless_below"] = 0.9
    with pytest.raises(DirectionalTorqueProtocolError, match="dead zone"):
        parse_stage1(record, thresholds)

    record, thresholds = _pairs()
    thresholds["pulse_tolerances"][0]["absolute"] = -0.02
    with pytest.raises(DirectionalTorqueProtocolError, match="pulse tolerance"):
        parse_stage1(record, thresholds)

    record, thresholds = _pairs()
    thresholds["pulse_tolerances"][0]["absolute"] = True
    with pytest.raises(DirectionalTorqueProtocolError, match="finite number"):
        parse_stage1(record, thresholds)

    record, thresholds = _pairs()
    thresholds["exclusions"] = ["weather"]
    with pytest.raises(DirectionalTorqueProtocolError, match="exclusion"):
        parse_stage1(record, thresholds)

    record, thresholds = _pairs()
    thresholds["held_out_swing_split"]["grouping"] = "frame"
    with pytest.raises(DirectionalTorqueProtocolError, match="grouping"):
        parse_stage1(record, thresholds)

    record, thresholds = _pairs()
    record["surprise"] = True
    with pytest.raises(DirectionalTorqueProtocolError, match="undeclared"):
        parse_stage1(record, thresholds)

    record, thresholds = _tampered(stage=7)
    with pytest.raises(DirectionalTorqueProtocolError, match="stage"):
        parse_stage1(record, thresholds)


def test_revision_fields_must_be_40_hex_revisions() -> None:
    for value in ("main", "b700e58", "z" * 40, "B" * 40):
        with pytest.raises(DirectionalTorqueProtocolError, match="revision"):
            _protocol(protocol_revision=value)
    with pytest.raises(DirectionalTorqueProtocolError, match="revision"):
        _protocol(real_swing_ud_commits=[LATER_REVISION[:39], "HEAD"])


def test_ancestor_gate_blocks_every_swing_revision_that_predates_preregistration() -> None:
    measured = _protocol(
        empirical_status="measured",
        stage2_publication_allowed=True,
        real_swing_ud_commits=[LATER_REVISION],
    )
    assert stage2_blockers(measured, lambda _left, _right: True) == ()

    with pytest.raises(Stage2NotClearedError, match="ancestor"):
        require_stage2_clearance(measured, lambda _left, _right: False)


def test_stage_two_is_refused_while_the_empirical_gate_is_unavailable() -> None:
    with pytest.raises(Stage2NotClearedError, match="unavailable"):
        require_stage2_clearance(_protocol(), lambda _left, _right: True)

    no_pin = _protocol(pinned_artifacts=[])
    with pytest.raises(Stage2NotClearedError, match="digest-pinned"):
        require_stage2_clearance(no_pin, lambda _left, _right: True)


def test_dead_zone_verdict_stays_unavailable_until_measured_evidence_exists() -> None:
    assert dead_zone_verdict(_protocol(), 0.9) == "unavailable"

    measured = _protocol(empirical_status="measured")
    assert dead_zone_verdict(measured, 0.049) == "useless"
    assert dead_zone_verdict(measured, 0.05) == "inconclusive"
    assert dead_zone_verdict(measured, 0.2) == "informative"

    for bad in (nan, inf, -0.1, "0.1", True):
        with pytest.raises(DirectionalTorqueProtocolError, match="relative gain"):
            dead_zone_verdict(measured, bad)


def test_declared_prose_cannot_exceed_the_authority_boundary() -> None:
    record, thresholds = _pairs()
    record["null_model"]["null_result_policy"] = "This proves an elite strategy for all golfers."
    with pytest.raises(DirectionalTorqueProtocolError, match="authority boundary"):
        parse_stage1(record, thresholds)


def test_cli_passes_the_record_and_fails_closed_on_a_false_claim(tmp_path: Path) -> None:
    assert main(["--root", str(ROOT)]) == 0

    lying = _pairs()[0]
    lying["stage2_publication_allowed"] = True
    lying_path = tmp_path / "stage1.json"
    lying_path.write_text(json.dumps(lying), encoding="utf-8")
    assert main(["--root", str(ROOT), "--record", str(lying_path)]) == 1


def test_cli_fails_closed_when_a_real_swing_commit_needs_a_clone(tmp_path: Path) -> None:
    record = _pairs()[0]
    record["empirical_status"] = "measured"
    record["stage2_publication_allowed"] = True
    record["real_swing_ud_commits"] = [LATER_REVISION]
    record_path = tmp_path / "stage1.json"
    record_path.write_text(json.dumps(record), encoding="utf-8")

    assert main(["--root", str(ROOT), "--record", str(record_path)]) == 1

    clone = tmp_path / "ud"
    (clone / ".git").mkdir(parents=True)
    assert main(["--root", str(ROOT), "--record", str(record_path), "--ud-root", str(clone)]) == 1
