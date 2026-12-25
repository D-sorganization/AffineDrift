"""Contracts for the read-only claim-gate -> explorer-payload handoff verifier (#5915).

Zero mocks: every case builds a real v1 bundle, a real claim manifest, and a real
explorer payload, and asserts with explicit guards so the suite survives ``python -O``.
"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from scripts.cf_cp import verify_explorer_bundle_mount as mount
from src.tools.morad_cf_cp_bundle import MoradIngestError
from tests.test_cf_cp_claim_evidence_gate_5915 import COMMIT, HOLM_PATH
from tests.test_cf_cp_claim_evidence_gate_5915 import _fixture as _gate_fixture
from tests.unit.tools.test_morad_cf_cp_bundle import _pin as _write_pin

REPO_ROOT = Path(__file__).resolve().parents[1]
RESULT_NAME = "ep1 effect size"
PIN_NAME = "approved_bundle_pin.json"


def _check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def _canon(document: Any) -> bytes:
    return json.dumps(document, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _snapshot(root: Path) -> dict[str, str]:
    return {
        str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


def _payload() -> dict[str, Any]:
    return {
        "schema": "affinedrift/cf-cp-explorer/v1",
        "bundle_id": "cf-cp-wp3",
        "protocol_id": "cf-cp-protocol",
        "source": {"repository": "D-sorganization/UpstreamDrift", "commit": COMMIT},
        "results": [{"name": RESULT_NAME, "value": 0.42, "absolute_tolerance": 0.0, "unit": "1"}],
        "comparisons": [],
    }


def _fixture(tmp_path: Path, payload: dict[str, Any] | None = None) -> tuple[Path, Path, Path]:
    bundle, _claims, claims_path = _gate_fixture(tmp_path)
    payload_path = tmp_path / "explorer_payload.json"
    payload_path.write_bytes(_canon(_payload() if payload is None else payload))
    _approve(tmp_path)
    return bundle, claims_path, payload_path


def _approve(tmp_path: Path, **over: Any) -> Path:
    """Stage the owner pin approving the fixture bundle, with optional field overrides."""
    identity = {"bundle_id": "cf-cp-wp3", "protocol_id": "cf-cp-protocol", "source_commit": COMMIT}
    return _write_pin(tmp_path, PIN_NAME, **(identity | over))


def _mount(bundle: Path, claims: Path, payload: Path) -> mount.ExplorerBundleMountReport:
    """Run the verifier against the pin staged beside the bundle."""
    pin_path = bundle.parent / PIN_NAME
    return mount.verify_explorer_bundle_mount(bundle, claims, payload, pin_path=pin_path)


def _argv(bundle: Path, claims: Path, payload: Path) -> list[str]:
    argv = ["--bundle-dir", str(bundle), "--claims", str(claims)]
    return [*argv, "--explorer-payload", str(payload)]


def _mutated(**changes: Any) -> dict[str, Any]:
    payload = _payload()
    payload.update(changes)
    return payload


def _result(**changes: Any) -> list[dict[str, Any]]:
    return [{**_payload()["results"][0], **changes}]


def test_handoff_passes_deterministically_with_zero_disk_writes(tmp_path: Path) -> None:
    paths = _fixture(tmp_path)
    before = _snapshot(tmp_path)
    first = _mount(*paths)
    second = _mount(*paths)
    _check(first == second, "report must be deterministic across identical calls")
    _check((first.ok, first.checked_claims, first.checked_results) == (True, 2, 1), "counts")
    _check(first.upstream_commit == COMMIT and first.bundle_id == "cf-cp-wp3", "provenance")
    _check(len(first.handoff_sha256) == 64, "handoff_sha256 must be 64-hex")
    _check(int(first.handoff_sha256, 16) >= 0, "handoff_sha256 must be hex")
    _check(first.max_result_drift == 0.0, "identical numbers must have zero drift")
    _check(_snapshot(tmp_path) == before, "verifier must perform zero disk writes")


def test_handoff_digest_binds_payload_bytes(tmp_path: Path) -> None:
    clean = _mount(*_fixture(tmp_path / "a"))
    shifted = _mutated(results=_result(value=0.42 + 1e-13))
    drifted = _mount(*_fixture(tmp_path / "b", shifted))
    _check(0.0 < drifted.max_result_drift <= 1e-12, "in-tolerance drift must pass and be reported")
    _check(clean.handoff_sha256 != drifted.handoff_sha256, "digest must bind payload numbers")


def test_bundle_tamper_blocks_mount_before_payload_is_read(tmp_path: Path) -> None:
    bundle, claims_path, payload_path = _fixture(tmp_path)
    target = bundle / HOLM_PATH
    target.write_bytes(target.read_bytes() + b" ")
    payload_path.write_text("not json", encoding="utf-8")  # must never be reached
    before = _snapshot(tmp_path)
    with pytest.raises(mount.ExplorerMountGateError):
        _mount(bundle, claims_path, payload_path)
    _check(_snapshot(tmp_path) == before, "failed run must perform zero disk writes")


def _stage_refused_pin(tmp_path: Path, case: str) -> None:
    """Leave the bundle, claims and payload valid, but withdraw or spoil the approval."""
    pin = tmp_path / PIN_NAME
    if case == "absent":
        pin.unlink()
    elif case == "not_json":
        pin.write_text("not json", encoding="utf-8")
    elif case == "missing_field":
        pin.write_text("{}", encoding="utf-8")
    else:
        _approve(tmp_path, **{case: "b" * 40})


PIN_REFUSALS = [
    ("absent", mount.ExplorerMountContractError, 2),
    ("not_json", mount.ExplorerMountContractError, 2),
    ("missing_field", mount.ExplorerMountContractError, 2),
    ("bundle_id", mount.ExplorerMountGateError, 1),
    ("protocol_id", mount.ExplorerMountGateError, 1),
    ("source_repository", mount.ExplorerMountGateError, 1),
    ("source_commit", mount.ExplorerMountGateError, 1),
]


@pytest.mark.parametrize(("case", "error", "_code"), PIN_REFUSALS)
def test_unapproved_bundle_never_mounts(
    tmp_path: Path, case: str, error: type[Exception], _code: int
) -> None:
    """A verifier-clean bundle with matching claims still needs the owner pin."""
    paths = _fixture(tmp_path)
    _stage_refused_pin(tmp_path, case)
    with pytest.raises(error, match="owner pin") as caught:
        _mount(*paths)
    _check(isinstance(caught.value.__cause__, MoradIngestError), "ingest refusal must be chained")


@pytest.mark.parametrize(("case", "_error", "code"), PIN_REFUSALS)
def test_cli_exit_code_for_each_pin_refusal(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    case: str,
    _error: type[Exception],
    code: int,
) -> None:
    argv = [*_argv(*_fixture(tmp_path)), "--pin-file", str(tmp_path / PIN_NAME)]
    _check(mount.main(argv) == 0, "the approved bundle must mount")
    capsys.readouterr()
    _stage_refused_pin(tmp_path, case)
    _check(mount.main(argv) == code, f"{case} must exit {code}")
    captured = capsys.readouterr()
    _check("owner pin" in captured.err and not captured.out, "refusal goes to stderr only")


def test_omitted_pin_uses_the_default_pin_and_refuses(tmp_path: Path) -> None:
    """There is no skip mode: the fixture bundle is never what the default pin approves."""
    paths = _fixture(tmp_path)
    with pytest.raises(mount.ExplorerMountError, match="owner pin"):
        mount.verify_explorer_bundle_mount(*paths)
    _check(mount.main(_argv(*paths)) != 0, "CLI without --pin-file must refuse")


def test_absent_pin_is_reported_before_claims_or_payload_are_read(tmp_path: Path) -> None:
    bundle, claims_path, payload_path = _fixture(tmp_path)
    for path in (tmp_path / PIN_NAME, claims_path, payload_path):
        path.unlink()
    with pytest.raises(mount.ExplorerMountContractError, match="no approved CF/CP bundle pin"):
        _mount(bundle, claims_path, payload_path)


@pytest.mark.parametrize("bad", [None, True, False, 1, "approved_bundle_pin.json"])
def test_wrong_type_pin_path_is_a_contract_error(tmp_path: Path, bad: Any) -> None:
    with pytest.raises(mount.ExplorerMountContractError, match="owner pin path must be a Path"):
        mount.verify_explorer_bundle_mount(*_fixture(tmp_path), pin_path=bad)


@pytest.mark.parametrize(
    "payload",
    [
        _mutated(bundle_id="other-bundle"),
        _mutated(source={"repository": "D-sorganization/UpstreamDrift", "commit": "b" * 40}),
        _mutated(source={"repository": "someone/fork", "commit": COMMIT}),
        _mutated(protocol_id="other-protocol"),
    ],
    ids=["bundle_id", "commit", "repository", "protocol_id"],
)
def test_provenance_mismatch_rejected(tmp_path: Path, payload: dict[str, Any]) -> None:
    with pytest.raises(mount.ExplorerMountProvenanceError):
        _mount(*_fixture(tmp_path, payload))


@pytest.mark.parametrize(
    "payload",
    [
        _mutated(results=_result(value=0.42 + 5e-12)),
        _mutated(results=_result(absolute_tolerance=0.5)),
        _mutated(results=_result(unit="deg")),
        _mutated(results=_result(name="ep2 effect size")),
        _mutated(results=[]),
    ],
    ids=["value", "tolerance", "unit", "unknown_name", "missing_result"],
)
def test_result_drift_from_gated_bundle_rejected(tmp_path: Path, payload: dict[str, Any]) -> None:
    with pytest.raises(mount.ExplorerMountDriftError):
        _mount(*_fixture(tmp_path, payload))


@pytest.mark.parametrize(
    "payload",
    [
        _mutated(schema="affinedrift/cf-cp-explorer/v0"),
        _mutated(results=_result(value=True)),
        _mutated(results="not-a-list"),
    ],
    ids=["schema", "bool_value", "results_type"],
)
def test_payload_contract_violation_rejected(tmp_path: Path, payload: dict[str, Any]) -> None:
    with pytest.raises(mount.ExplorerMountContractError):
        _mount(*_fixture(tmp_path, payload))


@pytest.mark.parametrize("text", ["NaN", "Infinity", "[]", "\xff"])
def test_non_strict_payload_document_rejected(tmp_path: Path, text: str) -> None:
    bundle, claims_path, payload_path = _fixture(tmp_path)
    raw = json.dumps(_payload()).replace("0.42", text) if text in ("NaN", "Infinity") else text
    payload_path.write_bytes(raw.encode("latin-1"))
    with pytest.raises(mount.ExplorerMountContractError):
        _mount(bundle, claims_path, payload_path)


@pytest.mark.parametrize(
    "label",
    [
        "Panel th_de2fbca9a442",
        "Panel TH_DE2FBCA9A442",
        "legacy zvcf(x) term",
        "legacy ZVCF(x) term",
        "zvcf/1",
        "ZVCF/1",
    ],
)
def test_hygiene_leak_in_any_payload_string_rejected(tmp_path: Path, label: str) -> None:
    payload = _mutated(protocol_id=label)
    with pytest.raises(mount.ExplorerMountHygieneError):
        _mount(*_fixture(tmp_path, payload))


def test_cli_exit_codes_under_python_o(tmp_path: Path) -> None:
    def run(payload: dict[str, Any], sub: str) -> subprocess.CompletedProcess[str]:
        argv = _argv(*_fixture(tmp_path / sub, payload))
        argv += ["--pin-file", str(tmp_path / sub / PIN_NAME)]
        module = "scripts.cf_cp.verify_explorer_bundle_mount"
        command = [sys.executable, "-O", "-m", module, *argv]
        return subprocess.run(command, cwd=REPO_ROOT, capture_output=True, text=True, check=False)

    clean = run(_payload(), "ok")
    _check(clean.returncode == 0, f"clean run must exit 0: {clean.stderr}")
    _check(json.loads(clean.stdout)["ok"] is True, "clean run must print ok=true JSON")
    drift = run(_mutated(results=_result(value=0.5)), "drift")
    _check(drift.returncode == 1, f"drift must exit 1, got {drift.returncode}")
    contract = run(_mutated(schema="wrong"), "contract")
    _check(contract.returncode == 2, f"contract error must exit 2, got {contract.returncode}")


def test_non_finite_drift_fails_closed() -> None:
    with pytest.raises(mount.ExplorerMountDriftError):
        mount._number_drift(float("nan"), 0.42, "nan")


def test_duplicate_declared_result_names_rejected() -> None:
    entry = _payload()["results"][0]
    manifest = {"declared_results": [entry, entry]}
    with pytest.raises(mount.ExplorerMountDriftError):
        mount._verify_results(_payload(), manifest)


#: a declared value large enough that the relative tolerance, not atol, governs
LARGE_VALUE = 1.0e6


def test_result_rtol_comes_from_the_settings_file_with_a_source() -> None:
    raw = json.loads(mount.SETTINGS_PATH.read_text(encoding="utf-8"))
    _check(raw["result_rtol"] == mount.RESULT_RTOL, "RESULT_RTOL must be the settings value")
    _check(bool(raw["sources"]["result_rtol"].strip()), "result_rtol needs a source note")


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -1e-12, 1.0, True, "1e-12", None])
def test_invalid_result_rtol_setting_fails_closed(tmp_path: Path, bad: object) -> None:
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"result_rtol": bad}), encoding="utf-8")
    with pytest.raises(mount.ExplorerMountContractError, match="result_rtol"):
        mount.load_result_rtol(path)


def test_relative_drift_is_bounded_by_the_configured_rtol() -> None:
    inside = LARGE_VALUE * (1.0 + 0.5 * mount.RESULT_RTOL)
    _check(mount._number_drift(inside, LARGE_VALUE, "inside") > 0.0, "inside drift must pass")
    beyond = LARGE_VALUE * (1.0 + 2.0 * mount.RESULT_RTOL)
    with pytest.raises(mount.ExplorerMountDriftError):
        mount._number_drift(beyond, LARGE_VALUE, "beyond")


#: (id, text in the valid payload, ambiguous or unrepresentable replacement, refusal)
UNREADABLE_PAYLOADS = [
    ("repeated_top", "{", '{"bundle_id": "other-bundle", ', "repeats"),
    ("repeated_nested", '"value": 0.42', '"value": 9.9, "value": 0.42', "repeats"),
    ("int_past_digit_limit", "0.42", "1" * 5000, "not valid JSON"),
]


@pytest.mark.parametrize(
    ("old", "new", "match"),
    [case[1:] for case in UNREADABLE_PAYLOADS],
    ids=[case[0] for case in UNREADABLE_PAYLOADS],
)
def test_payload_without_one_reading_is_a_contract_error(
    tmp_path: Path, capsys: pytest.CaptureFixture[str], old: str, new: str, match: str
) -> None:
    paths = _fixture(tmp_path)
    paths[2].write_text(json.dumps(_payload()).replace(old, new, 1), encoding="utf-8")
    with pytest.raises(mount.ExplorerMountContractError, match=match):
        _mount(*paths)
    argv = [*_argv(*paths), "--pin-file", str(tmp_path / PIN_NAME)]
    _check(mount.main(argv) == 2, "an unreadable payload must exit 2")
    _check(not capsys.readouterr().out, "refusal goes to stderr only")


@pytest.mark.parametrize(
    ("text", "match"),
    [
        ('{"result_rtol": 0.5, "result_rtol": 1e-12}', "repeats"),
        ('{"result_rtol": 1' + "0" * 400 + "}", "result_rtol"),
        ("[]", "JSON object"),
    ],
    ids=["repeated", "int_past_float64", "not_object"],
)
def test_settings_without_one_reading_fail_closed(tmp_path: Path, text: str, match: str) -> None:
    path = tmp_path / "settings.json"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(mount.ExplorerMountContractError, match=match):
        mount.load_result_rtol(path)


def test_non_utf8_settings_file_fails_closed_as_contract_error(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_bytes(b"\xff\xfe")
    with pytest.raises(mount.ExplorerMountContractError, match="UTF-8"):
        mount.load_result_rtol(path)


@pytest.mark.parametrize(
    "canonical_label",
    [
        "Pointwise ZVCF (`zvcf/2`) Names the Control Operand",
        "Pointwise ZVCF (control) components.",
        "The ZVCF (Zero-Velocity Counterfactual) effect.",
    ],
)
def test_mount_accepts_canonical_zvcf_prose(tmp_path: Path, canonical_label: str) -> None:
    bundle, claims_path, payload_path = _fixture(tmp_path)
    claims_data = json.loads(claims_path.read_text(encoding="utf-8"))
    claims_data["claims"][0]["summary"] = canonical_label
    claims_path.write_text(json.dumps(claims_data), encoding="utf-8")
    receipt = _mount(bundle, claims_path, payload_path)
    _check(len(receipt.handoff_sha256) == 64, "canonical ZVCF prose must mount cleanly")
