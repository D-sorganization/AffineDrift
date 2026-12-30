"""Stage-1 preregistration and Stage-2 ancestry contracts for issue #6401."""

from __future__ import annotations

import ast
import copy
import json
import shutil
import subprocess
import sys
from collections.abc import Callable
from dataclasses import replace
from math import inf, nan
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from scripts import check_directional_torque_authority_stage1 as gate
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
PRE_FREEZE_REVISION = "b700e58941205af6f673f13ebbffcd30f8cca9d8"
RUNTIME_GATE_MODULES = (
    ROOT / "scripts/check_directional_torque_authority_stage1.py",
    ROOT / "src/affine_control/directional_torque_protocol.py",
)


def _pairs() -> tuple[dict[str, Any], dict[str, Any]]:
    """Return mutable copies of the two published Stage-1 contracts."""
    record: dict[str, Any] = copy.deepcopy(load_json(RECORD_PATH))
    thresholds: dict[str, Any] = copy.deepcopy(load_json(THRESHOLD_PATH))
    return record, thresholds


def _protocol(**overrides: Any) -> Stage1Protocol:
    record, thresholds = _pairs()
    record.update(overrides)
    return parse_stage1(record, thresholds)


def _yes(_left: str, _right: str) -> bool:
    return True


def _no(_left: str, _right: str) -> bool:
    return False


def _git(clone: Path, *args: str) -> str:
    """Run one git command in a throwaway clone and return its trimmed output."""
    git = shutil.which("git")
    assert git, "the ancestry gate is a git contract; the test needs git on PATH"
    identity = ("-c", "user.name=t", "-c", "user.email=t@example.invalid")
    done = subprocess.run(
        [git, "-C", str(clone), *identity, *args], capture_output=True, text=True, check=True
    )
    return done.stdout.strip()


def _commit(clone: Path, text: str, path: str = "note.md") -> str:
    """Commit one file and return the new revision."""
    target = clone / path
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    _git(clone, "add", path)
    _git(clone, "commit", "-q", "--no-gpg-sign", "-m", "note")
    return _git(clone, "rev-parse", "HEAD")


def _clone(tmp_path: Path) -> Path:
    """Return an empty throwaway stand-in for the UpstreamDrift clone."""
    clone = tmp_path / "ud"
    clone.mkdir()
    _git(clone, "init", "-q")
    return clone


def _manifest(**overrides: Any) -> dict[str, Any]:
    """Return the manifest UpstreamDrift must commit to record the published pins."""
    record = _pairs()[0]
    manifest = {
        "schema_version": gate.UD_MANIFEST_SCHEMA,
        "protocol_id": record["protocol_id"],
        "pinned_artifacts": record["pinned_artifacts"],
    }
    return {**manifest, **overrides}


def _measured(**overrides: Any) -> Stage1Protocol:
    """Return a record whose every other Stage-2 gate is already satisfied."""
    return _protocol(
        empirical_status="measured",
        stage2_publication_allowed=True,
        real_swing_ud_commits=[LATER_REVISION],
        **overrides,
    )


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
        require_stage2_clearance(tampered, _yes, records_digest=_yes)

    escaped = replace(protocol, pinned_artifacts=(DigestPin("data/../SPEC.md", "0" * 64),))
    with pytest.raises(DirectionalTorqueProtocolError, match="traversal"):
        require_stage2_clearance(escaped, _yes, records_digest=_yes)

    ghost = replace(
        protocol, pinned_artifacts=(DigestPin("data/research_protocols/ghost.json", "0" * 64),)
    )
    with pytest.raises(DirectionalTorqueProtocolError, match="Missing"):
        require_stage2_clearance(ghost, _yes, records_digest=_yes)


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
    assert stage2_blockers(measured, _yes, records_digest=_yes) == ()

    with pytest.raises(Stage2NotClearedError, match="ancestor"):
        require_stage2_clearance(measured, _no, records_digest=_yes)


def test_gate_blocks_a_frozen_revision_that_never_recorded_the_thresholds() -> None:
    """Ancestry proves preregistration only if the ancestor already held the thresholds."""
    measured = _protocol(
        empirical_status="measured",
        stage2_publication_allowed=True,
        real_swing_ud_commits=[LATER_REVISION],
    )
    asked: list[tuple[str, str]] = []

    def records(revision: str, sha256: str) -> bool:
        asked.append((revision, sha256))
        return False

    with pytest.raises(Stage2NotClearedError, match="does not record"):
        require_stage2_clearance(measured, _yes, records_digest=records)
    assert asked == [(measured.protocol_revision, measured.pinned_artifacts[0].sha256)]


def test_published_revision_is_not_the_one_that_predates_the_thresholds() -> None:
    """b700e589 is dated 2026-10-13; the thresholds were frozen on 2026-12-27."""
    assert load_stage1(RECORD_PATH, ROOT).protocol_revision != PRE_FREEZE_REVISION


def test_stage_two_is_refused_while_the_empirical_gate_is_unavailable() -> None:
    with pytest.raises(Stage2NotClearedError, match="unavailable"):
        require_stage2_clearance(_protocol(), _yes, records_digest=_yes)

    no_pin = _protocol(pinned_artifacts=[])
    with pytest.raises(Stage2NotClearedError, match="digest-pinned"):
        require_stage2_clearance(no_pin, _yes, records_digest=_yes)


def test_dead_zone_verdict_stays_unavailable_until_measured_evidence_exists() -> None:
    assert dead_zone_verdict(_protocol(), 0.9) == "unavailable"

    measured = _protocol(empirical_status="measured")
    assert dead_zone_verdict(measured, 0.049) == "useless"
    assert dead_zone_verdict(measured, 0.05) == "inconclusive"
    assert dead_zone_verdict(measured, 0.2) == "informative"

    for bad in (nan, inf, -1.000001, "0.1", True):
        with pytest.raises(DirectionalTorqueProtocolError, match="relative gain"):
            dead_zone_verdict(measured, bad)


@pytest.mark.parametrize("shortfall", [-1.0, -0.3, -1e-12, 0.0])
def test_an_effect_that_falls_short_of_the_null_is_adjudicated_as_null(shortfall: float) -> None:
    """G = |dyn|/|null| - 1 spans [-1, inf), and the policy records a shortfall as null."""
    assert dead_zone_verdict(_protocol(empirical_status="measured"), shortfall) == "useless"
    assert dead_zone_verdict(_protocol(), shortfall) == "unavailable"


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


def test_cli_accepts_only_swings_run_after_the_thresholds_were_recorded(tmp_path: Path) -> None:
    clone = _clone(tmp_path)
    before = _commit(clone, "no thresholds yet")
    prose = _commit(clone, f"thresholds {_pairs()[0]['pinned_artifacts'][0]['sha256']}")
    frozen = _commit(clone, json.dumps(_manifest()), gate.UD_MANIFEST_PATH)
    swing = _commit(clone, "swing run")

    def verdict(protocol_revision: str, swing_revision: str) -> int:
        record = _pairs()[0]
        record["empirical_status"] = "measured"
        record["stage2_publication_allowed"] = True
        record["protocol_revision"] = protocol_revision
        record["real_swing_ud_commits"] = [swing_revision]
        path = tmp_path / "stage1.json"
        path.write_text(json.dumps(record), encoding="utf-8")
        return main(["--root", str(ROOT), "--record", str(path), "--ud-root", str(clone)])

    assert verdict(frozen, swing) == 0
    assert verdict(frozen, before) == 1
    assert verdict(before, swing) == 1
    assert verdict(prose, swing) == 1


def test_only_the_structured_manifest_records_a_digest(tmp_path: Path) -> None:
    """A digest in a comment, a document or the wrong field preregisters nothing."""
    clone = _clone(tmp_path)
    protocol = load_stage1(RECORD_PATH, ROOT)
    pin = protocol.pinned_artifacts[0]
    records = gate._git_records(clone, protocol)

    spoofs = [
        _commit(clone, f"# pinned at {pin.sha256}, which authorizes nothing\n", "docs/note.md"),
        _commit(clone, f"DIGEST = 1  # {pin.sha256}\n", "src/config/pins.py"),
        _commit(clone, json.dumps(_manifest()), "elsewhere.json"),
    ]
    wrong_entry = {"path": pin.path, "sha256": "0" * 64}
    documents: tuple[object, ...] = (
        f"// {pin.sha256}",
        [_manifest()],
        _manifest(comment=pin.sha256),
        _manifest(schema_version="other/v1"),
        _manifest(protocol_id="another-protocol"),
        _manifest(pinned_artifacts=pin.sha256),
        _manifest(pinned_artifacts=[pin.sha256]),
        _manifest(pinned_artifacts=[{"path": "other.json", "sha256": pin.sha256}]),
        _manifest(pinned_artifacts=[{**wrong_entry, "note": pin.sha256}]),
    )
    for document in documents:
        text = document if isinstance(document, str) else json.dumps(document)
        spoofs.append(_commit(clone, text, gate.UD_MANIFEST_PATH))
    good = json.dumps(_manifest())
    spoofs.append(_commit(clone, good[:-1] + ', "protocol_id": "x"}', gate.UD_MANIFEST_PATH))
    for revision in spoofs:
        assert records(revision, pin.sha256) is False, revision

    frozen = _commit(clone, good, gate.UD_MANIFEST_PATH)
    assert records(frozen, pin.sha256) is True
    assert records(frozen, "0" * 64) is False
    assert records(spoofs[-1], pin.sha256) is False


BAD_REVISIONS = ("--all", "-h", "HEAD", "", "main", "A" * 40, "a" * 39, "a" * 40 + "\n")
BAD_DIGESTS = ("", "--all", "a" * 63, "A" * 64, "a" * 64 + "\n")


def test_malformed_arguments_never_reach_git(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """An empty digest or a flag must be refused before a git process exists."""

    def spawned(*args: object, **_kwargs: object) -> object:
        raise AssertionError(f"git was spawned with {args}")

    monkeypatch.setattr(gate.subprocess, "run", spawned)
    records = gate._git_records(tmp_path, load_stage1(RECORD_PATH, ROOT))
    ancestor = gate._git_ancestor(tmp_path)
    for revision in BAD_REVISIONS:
        assert records(revision, "a" * 64) is False
        assert ancestor(revision, LATER_REVISION) is False
        assert ancestor(LATER_REVISION, revision) is False
    for sha256 in BAD_DIGESTS:
        assert records(LATER_REVISION, sha256) is False


@pytest.mark.parametrize(
    "error",
    [FileNotFoundError("git"), PermissionError("git"), subprocess.TimeoutExpired("git", 15)],
)
def test_a_missing_or_hung_git_fails_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error: Exception
) -> None:
    seen: list[dict[str, Any]] = []

    def broken(*_args: object, **kwargs: Any) -> object:
        seen.append(kwargs)
        raise error

    monkeypatch.setattr(gate.subprocess, "run", broken)
    protocol = load_stage1(RECORD_PATH, ROOT)
    assert gate._git_succeeds(tmp_path, "status") is False
    assert gate._git_ancestor(tmp_path)(LATER_REVISION, LATER_REVISION) is False
    records = gate._git_records(tmp_path, protocol)
    assert records(LATER_REVISION, protocol.pinned_artifacts[0].sha256) is False
    assert len(seen) == 3
    for kwargs in seen:
        assert kwargs["timeout"] == 15
        assert kwargs["stdin"] is subprocess.DEVNULL


def test_a_clone_path_that_is_not_a_directory_never_spawns_git(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[object] = []
    monkeypatch.setattr(gate.subprocess, "run", lambda *args, **_kwargs: calls.append(args))
    file_path = tmp_path / "file"
    file_path.write_text("", encoding="utf-8")
    assert gate._git_succeeds(tmp_path / "absent", "status") is False
    assert gate._git_succeeds(file_path, "status") is False
    assert calls == []


@pytest.mark.parametrize("answer", [1, "yes", np.True_, None, 0, [True]])
def test_only_a_literal_true_clears_a_predicate(answer: Any) -> None:
    def loose(_left: str, _right: str) -> Any:
        return answer

    with pytest.raises(Stage2NotClearedError, match="does not record"):
        require_stage2_clearance(_measured(), _yes, records_digest=loose)
    with pytest.raises(Stage2NotClearedError, match="not an ancestor"):
        require_stage2_clearance(_measured(), loose, records_digest=_yes)


@pytest.mark.parametrize("check", [stage2_blockers, require_stage2_clearance])
def test_gate_rejects_malformed_inputs_before_asking(check: Callable[..., object]) -> None:
    """A protocol built without the parser must not smuggle a ref or an empty digest in."""
    good = _measured()
    path = good.pinned_artifacts[0].path
    for predicate in (None, True, "yes"):
        with pytest.raises(DirectionalTorqueProtocolError, match="records_digest must be callable"):
            check(good, _yes, records_digest=predicate)
        with pytest.raises(DirectionalTorqueProtocolError, match="is_ancestor must be callable"):
            check(good, predicate, records_digest=_yes)
    for revision in BAD_REVISIONS:
        with pytest.raises(DirectionalTorqueProtocolError, match="protocol_revision must be"):
            check(replace(good, protocol_revision=revision), _yes, records_digest=_yes)
        with pytest.raises(DirectionalTorqueProtocolError, match="real_swing_ud_commits entry"):
            check(replace(good, real_swing_ud_commits=(revision,)), _yes, records_digest=_yes)
    for sha256 in BAD_DIGESTS:
        pins = (DigestPin(path, sha256),)
        with pytest.raises(DirectionalTorqueProtocolError, match="64-hex"):
            check(replace(good, pinned_artifacts=pins), _yes, records_digest=_yes)


@pytest.mark.parametrize("status", ["unavailable", "measured"])
@pytest.mark.parametrize(
    "gain", [True, False, np.True_, np.False_, nan, inf, -inf, -1.0001, None, "0.1"]
)
def test_dead_zone_rejects_a_gain_that_is_not_one(status: str, gain: Any) -> None:
    with pytest.raises(DirectionalTorqueProtocolError, match="relative gain"):
        dead_zone_verdict(_protocol(empirical_status=status), gain)


@pytest.mark.parametrize("status", ["unavailable", "measured"])
@pytest.mark.parametrize("band", ["useless_below", "inconclusive_below"])
@pytest.mark.parametrize("value", [nan, inf, -inf, -1.0, True])
def test_dead_zone_rejects_a_corrupt_band_in_every_status(
    status: str, band: str, value: float
) -> None:
    corrupt = replace(_protocol(empirical_status=status), **{band: value})
    with pytest.raises(DirectionalTorqueProtocolError, match="dead zone"):
        dead_zone_verdict(corrupt, 0.1)


@pytest.mark.parametrize("module", RUNTIME_GATE_MODULES, ids=lambda path: path.stem)
def test_runtime_gate_never_relies_on_assert(module: Path) -> None:
    """``python -O`` strips assert statements, so a gate must not lean on one."""
    tree = ast.parse(module.read_text(encoding="utf-8"))
    assert [node.lineno for node in ast.walk(tree) if isinstance(node, ast.Assert)] == []


def test_gate_still_refuses_a_false_claim_under_python_dash_o(tmp_path: Path) -> None:
    record = _pairs()[0]
    record["stage2_publication_allowed"] = True
    path = tmp_path / "stage1.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    command = [sys.executable, "-O", str(RUNTIME_GATE_MODULES[0])]
    honest = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
    lying = subprocess.run(
        [*command, "--record", str(path)], cwd=ROOT, capture_output=True, text=True, check=False
    )
    assert (honest.returncode, lying.returncode) == (0, 1), lying.stderr
    assert "claimed but blocked" in lying.stderr
