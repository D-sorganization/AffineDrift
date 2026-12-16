"""Contracts for the CF/CP claim-to-bundle evidence and CI/effect-size gate (#5915)."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from scripts.cf_cp import verify_claim_evidence_gate as gate

REPO_ROOT = Path(__file__).resolve().parents[1]
HOLM_PATH = "artifacts/wp3_holm_inference.json"
QUAL_PATH = "artifacts/wp4_perturbation_qualification.json"
COMMIT = "a" * 40
EP1 = {"point_estimate": 0.60, "effect_size": 0.42, "ci_lower": 0.18, "ci_upper": 1.02}
HOLM = {**EP1, "adjusted_p": 0.032, "rejected": True}


def _canon(document: Any) -> bytes:
    return json.dumps(document, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _claim(claim_id: str, tier: str, artifact_sha: str) -> dict[str, Any]:
    return {
        **EP1,
        "claim_id": claim_id,
        "summary": f"Endpoint ep1 counterfactual effect ({tier}).",
        "hypothesis_tier": tier,
        "evidence_path": HOLM_PATH,
        "artifact_sha256": artifact_sha,
        "evidence_key": "endpoints.ep1",
        "confidence_level": 0.95,
        "holm_endpoint": "ep1",
        "p_adj": 0.032,
        "claims_significant": True,
        "model_conditioned_label": tier == "H2",
    }


def _fixture(tmp_path: Path, ep1: dict[str, Any] | None = None, qual_passed: bool = True) -> Any:
    """Build a schema-valid v1 bundle plus aligned claims; return (bundle, claims, path)."""
    bundle = tmp_path / "bundle"
    record = dict(HOLM if ep1 is None else ep1)
    files = {
        HOLM_PATH: _canon({"endpoints": {"ep1": record}, "ep1_effect_size": record["effect_size"]}),
        QUAL_PATH: _canon({"budget": "cf_cp_qualification", "passed": qual_passed}),
    }
    (bundle / "artifacts").mkdir(parents=True)
    for path, data in files.items():
        (bundle / path).write_bytes(data)
    result = {"name": "ep1 effect size", "value": record["effect_size"], "unit": "1"}
    result |= {"absolute_tolerance": 0.0, "evidence_path": HOLM_PATH}
    manifest_bytes = _canon(
        {
            "schema_version": "affinedrift.reproducibility-bundle/v1",
            "bundle_id": "cf-cp-wp3",
            "protocol_id": "cf-cp-protocol",
            "source": {"repository": "D-sorganization/UpstreamDrift", "commit": COMMIT},
            "environment_pins": {"python": "3.12.14"},
            "artifacts": [
                {"path": p, "sha256": _sha(d), "byte_size": len(d), "kind": "result"}
                for p, d in files.items()
            ],
            "declared_results": [result | {"evidence_key": "ep1_effect_size"}],
        }
    )
    (bundle / "bundle_manifest.json").write_bytes(manifest_bytes)
    holm_sha = _sha(files[HOLM_PATH])
    claims = {
        "schema_version": "affinedrift.cf-cp-claim-evidence/v1",
        "bundle_manifest_sha256": _sha(manifest_bytes),
        "upstream_commit": COMMIT,
        "claims": [_claim("c-h1", "H1", holm_sha), _claim("c-h2", "H2", holm_sha)],
    }
    claims_path = tmp_path / "claims.json"
    _save(claims_path, claims)
    return bundle, claims, claims_path


def _save(path: Path, claims: dict[str, Any]) -> None:
    path.write_text(json.dumps(claims), encoding="utf-8")


def _snapshot(root: Path) -> dict[str, bytes]:
    return {str(p): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def test_gate_passes_on_verified_bundle_and_aligned_claims(tmp_path: Path) -> None:
    bundle, _claims, claims_path = _fixture(tmp_path)
    before = _snapshot(tmp_path)
    report = gate.verify_claim_evidence_gate(bundle, claims_path)
    assert (report.ok, report.checked_claims, report.upstream_commit) == (True, 2, COMMIT)
    assert max(report.max_numeric_drift, report.max_holm_drift) <= 1e-15
    assert _snapshot(tmp_path) == before


@pytest.mark.parametrize("case", ["manifest_sha", "tampered_artifact", "escape", "claim_sha"])
def test_stale_manifest_or_artifact_sha_fails_closed(tmp_path: Path, case: str) -> None:
    bundle, claims, claims_path = _fixture(tmp_path)
    if case == "manifest_sha":
        digest = claims["bundle_manifest_sha256"]
        claims["bundle_manifest_sha256"] = ("0" if digest[0] != "0" else "1") + digest[1:]
    elif case == "tampered_artifact":
        target = bundle / HOLM_PATH
        target.write_bytes(target.read_bytes().replace(b"0.6", b"0.7"))
    elif case == "claim_sha":
        claims["claims"][0]["artifact_sha256"] = "f" * 64
    else:
        claims["claims"][0]["evidence_path"] = "../escape.json"
    claims["claims"][0]["effect_size"] = True  # numbers must never be reached
    _save(claims_path, claims)
    with pytest.raises(gate.ClaimBundleLockError):
        gate.verify_claim_evidence_gate(bundle, claims_path)


def test_point_estimate_effect_size_and_ci_tolerances(tmp_path: Path) -> None:
    bundle, claims, claims_path = _fixture(tmp_path)
    claims["claims"][0]["effect_size"] = 0.42 + 5e-13
    _save(claims_path, claims)
    report = gate.verify_claim_evidence_gate(bundle, claims_path)
    assert 0.0 < report.max_numeric_drift <= 1e-12
    claims["claims"][0]["effect_size"] = 0.42 + 5e-12
    _save(claims_path, claims)
    with pytest.raises(gate.ClaimNumericDriftError, match="c-h1"):
        gate.verify_claim_evidence_gate(bundle, claims_path)
    claims["claims"][0]["effect_size"] = 0.42
    claims["claims"][0]["ci_lower"], claims["claims"][0]["ci_upper"] = 1.05, 0.18
    _save(claims_path, claims)
    with pytest.raises(gate.ClaimContractError, match="c-h1"):
        gate.verify_claim_evidence_gate(bundle, claims_path)


@pytest.mark.parametrize("case", ["p_adj", "not_rejected", "straddles_zero"])
def test_holm_parity_and_significance_zero_crossing_gate(tmp_path: Path, case: str) -> None:
    ep1 = dict(HOLM)
    if case == "not_rejected":
        ep1["rejected"] = False
    if case == "straddles_zero":
        ep1["ci_lower"], ep1["ci_upper"] = -0.05, 0.85
    bundle, claims, claims_path = _fixture(tmp_path, ep1=ep1)
    claim = claims["claims"][0]
    claim["ci_lower"], claim["ci_upper"] = ep1["ci_lower"], ep1["ci_upper"]
    claims["claims"] = [claim]
    if case == "p_adj":
        claim["p_adj"] = 0.032 + 1e-14
    _save(claims_path, claims)
    with pytest.raises(gate.ClaimInferenceMismatchError, match="c-h1"):
        gate.verify_claim_evidence_gate(bundle, claims_path)


@pytest.mark.parametrize(
    ("case", "error"),
    [("wp4_failed", gate.ClaimQualificationError), ("unlabelled", gate.ClaimQualificationError)]
    + [(token, gate.ClaimHygieneError) for token in ("zvcf(x)", "th_de2fbca9a442", "zvcf/1")],
)
def test_h2_perturbation_gate_and_terminology_quarantine(
    tmp_path: Path, case: str, error: type[Exception]
) -> None:
    bundle, claims, claims_path = _fixture(tmp_path, qual_passed=case != "wp4_failed")
    if case == "unlabelled":
        claims["claims"][1]["model_conditioned_label"] = False
    elif case != "wp4_failed":
        claims["claims"][0]["summary"] = f"Leaked token {case} in prose."
    _save(claims_path, claims)
    with pytest.raises(error):
        gate.verify_claim_evidence_gate(bundle, claims_path)


@pytest.mark.parametrize(
    ("field", "value", "match"),
    [
        ("effect_size", True, "c-h1"),
        ("point_estimate", float("nan"), "non-finite"),  # refused while decoding
        ("ci_upper", float("inf"), "non-finite"),
        ("confidence_level", 1.0, "c-h1"),
        ("point_estimate", None, "c-h1"),
        ("point_estimate", "0.60", "c-h1"),
        ("atol", -1e-12, "atol"),
        ("schema_version", "v0", "schema_version"),
    ],
)
def test_pre_coercion_bool_nan_inf_rejected(
    tmp_path: Path, field: str, value: Any, match: str
) -> None:
    bundle, claims, claims_path = _fixture(tmp_path)
    (claims if match in ("atol", "schema_version") else claims["claims"][0])[field] = value
    _save(claims_path, claims)
    with pytest.raises(gate.ClaimContractError, match=match):
        gate.verify_claim_evidence_gate(bundle, claims_path)


def test_cli_exit_codes_and_json_report(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bundle, claims, claims_path = _fixture(tmp_path)
    before = _snapshot(tmp_path)
    argv = ["--bundle-dir", str(bundle), "--claims", str(claims_path)]
    assert gate.main(argv) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True
    assert _snapshot(tmp_path) == before
    claims["claims"][0]["point_estimate"] = 0.61
    _save(claims_path, claims)
    assert gate.main(argv) == 1
    claims["claims"][0]["point_estimate"] = False
    _save(claims_path, claims)
    assert gate.main(argv) == 2
    # python -O must keep the same fail-closed exit code (no bare asserts).
    claims["claims"][0]["point_estimate"] = True
    _save(claims_path, claims)
    module = ["-O", "-m", "scripts.cf_cp.verify_claim_evidence_gate"]
    command = [sys.executable, *module, *argv]
    completed = subprocess.run(command, cwd=REPO_ROOT, capture_output=True, text=True, timeout=60)
    assert completed.returncode == 2, completed.stderr
