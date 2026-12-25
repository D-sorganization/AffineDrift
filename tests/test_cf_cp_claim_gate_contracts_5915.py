"""Hardened DbC and hygiene contracts for the CF/CP claim-evidence gate (#5915).

Verifies case-insensitive full-leaf hygiene quarantine, unit-interval Holm
p-value bounds, and strict pre-coercion contracts for identifiers and paths.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from scripts.cf_cp import verify_claim_evidence_gate as gate
from tests.test_cf_cp_claim_evidence_gate_5915 import HOLM, _fixture, _save


@pytest.mark.parametrize(
    "token",
    ["ZVCF/1", "ZVCF(q)", "Zvcf(x)", "ZVCF / 1", "TH_DE2FBCA9A442", "th_DE2fbcA9a442"],
)
def test_hygiene_quarantine_is_case_insensitive_in_summary(tmp_path: Path, token: str) -> None:
    bundle, claims, claims_path = _fixture(tmp_path)
    claims["claims"][0]["summary"] = f"Prose leaking {token} must fail closed."
    _save(claims_path, claims)
    with pytest.raises(gate.ClaimHygieneError):
        gate.verify_claim_evidence_gate(bundle, claims_path)
    assert gate.main(["--bundle-dir", str(bundle), "--claims", str(claims_path)]) == 1


@pytest.mark.parametrize("token", ["th_de2fbca9a442", "TH_DE2FBCA9A442", "ZVCF/1", "ZVCF(x)"])
def test_hygiene_quarantine_covers_non_summary_claim_strings(tmp_path: Path, token: str) -> None:
    bundle, claims, claims_path = _fixture(tmp_path)
    claims["claims"][0]["claim_id"] = f"claim-{token}"
    _save(claims_path, claims)
    with pytest.raises(gate.ClaimHygieneError):
        gate.verify_claim_evidence_gate(bundle, claims_path)


@pytest.mark.parametrize("bad_p", [-1e-6, -0.5, 1.0 + 1e-6, 1.5])
def test_claim_p_adj_outside_unit_interval_fails_closed(tmp_path: Path, bad_p: float) -> None:
    ep1 = {**HOLM, "adjusted_p": bad_p}
    bundle, claims, claims_path = _fixture(tmp_path, ep1=ep1)
    claims["claims"][0]["p_adj"] = bad_p
    claims["claims"][1]["p_adj"] = bad_p
    _save(claims_path, claims)
    with pytest.raises(gate.ClaimContractError, match="p_adj"):
        gate.verify_claim_evidence_gate(bundle, claims_path)
    assert gate.main(["--bundle-dir", str(bundle), "--claims", str(claims_path)]) == 2


@pytest.mark.parametrize("bad_p", [-0.01, 1.05])
def test_artifact_adjusted_p_outside_unit_interval_fails_closed(
    tmp_path: Path, bad_p: float
) -> None:
    ep1 = {**HOLM, "adjusted_p": bad_p}
    bundle, _claims, claims_path = _fixture(tmp_path, ep1=ep1)
    with pytest.raises(gate.ClaimInferenceMismatchError, match="adjusted_p"):
        gate.verify_claim_evidence_gate(bundle, claims_path)
    assert gate.main(["--bundle-dir", str(bundle), "--claims", str(claims_path)]) == 1


@pytest.mark.parametrize("edge_p", [0.0, 1.0])
def test_boundary_holm_p_values_within_unit_interval_still_pass(
    tmp_path: Path, edge_p: float
) -> None:
    ep1 = {**HOLM, "adjusted_p": edge_p, "rejected": edge_p == 0.0}
    bundle, claims, claims_path = _fixture(tmp_path, ep1=ep1)
    for claim in claims["claims"]:
        claim["p_adj"] = edge_p
        claim["claims_significant"] = edge_p == 0.0
    _save(claims_path, claims)
    report = gate.verify_claim_evidence_gate(bundle, claims_path)
    assert report.ok is True


@pytest.mark.parametrize("bad_key", [None, 123, True, "", "   ", ".ep1", "ep1.", "endpoints..ep1"])
def test_malformed_evidence_key_raises_contract_error(tmp_path: Path, bad_key: Any) -> None:
    bundle, claims, claims_path = _fixture(tmp_path)
    claims["claims"][0]["evidence_key"] = bad_key
    _save(claims_path, claims)
    with pytest.raises(gate.ClaimContractError, match="evidence_key"):
        gate.verify_claim_evidence_gate(bundle, claims_path)
    assert gate.main(["--bundle-dir", str(bundle), "--claims", str(claims_path)]) == 2


@pytest.mark.parametrize("bad_endpoint", ["", "   ", 123, True, "a.b"])
def test_malformed_holm_endpoint_raises_contract_error(tmp_path: Path, bad_endpoint: Any) -> None:
    bundle, claims, claims_path = _fixture(tmp_path)
    claims["claims"][0]["holm_endpoint"] = bad_endpoint
    _save(claims_path, claims)
    with pytest.raises(gate.ClaimContractError, match="holm_endpoint"):
        gate.verify_claim_evidence_gate(bundle, claims_path)
    assert gate.main(["--bundle-dir", str(bundle), "--claims", str(claims_path)]) == 2


@pytest.mark.parametrize(("field", "value"), [("summary", "   "), ("claim_id", "   ")])
def test_whitespace_only_claim_text_raises_contract_error(
    tmp_path: Path, field: str, value: str
) -> None:
    bundle, claims, claims_path = _fixture(tmp_path)
    claims["claims"][0][field] = value
    _save(claims_path, claims)
    with pytest.raises(gate.ClaimContractError):
        gate.verify_claim_evidence_gate(bundle, claims_path)


@pytest.mark.parametrize("bad_flag", ["true", 1, None])
def test_non_bool_model_conditioned_label_raises_contract_error(
    tmp_path: Path, bad_flag: Any
) -> None:
    bundle, claims, claims_path = _fixture(tmp_path)
    claims["claims"][0]["model_conditioned_label"] = bad_flag
    _save(claims_path, claims)
    with pytest.raises(gate.ClaimContractError, match="model_conditioned_label"):
        gate.verify_claim_evidence_gate(bundle, claims_path)


@pytest.mark.parametrize("bad_path", [None, "bundle", 123, True])
def test_non_path_arguments_raise_contract_error(tmp_path: Path, bad_path: Any) -> None:
    bundle, _claims, claims_path = _fixture(tmp_path)
    with pytest.raises(gate.ClaimContractError, match="Path"):
        gate.verify_claim_evidence_gate(bad_path, claims_path)
    with pytest.raises(gate.ClaimContractError, match="Path"):
        gate.verify_claim_evidence_gate(bundle, bad_path)


@pytest.mark.parametrize(
    "canonical_summary",
    [
        "Pointwise ZVCF (`zvcf/2`) Names the Control Operand",
        "Pointwise ZVCF (control) components.",
        "The ZVCF (Zero-Velocity Counterfactual) effect.",
    ],
)
def test_canonical_zvcf_prose_is_accepted(tmp_path: Path, canonical_summary: str) -> None:
    bundle, claims, claims_path = _fixture(tmp_path)
    claims["claims"][0]["summary"] = canonical_summary
    _save(claims_path, claims)
    report = gate.verify_claim_evidence_gate(bundle, claims_path)
    assert report.checked_claims >= 1


@pytest.mark.parametrize("retired_token", ["ZVCF(q)", "zvcf(q)", "ZVCF/1", "ZVCF / 1", "zvcf/1"])
def test_retired_unary_zvcf_tokens_still_rejected(tmp_path: Path, retired_token: str) -> None:
    bundle, claims, claims_path = _fixture(tmp_path)
    claims["claims"][0]["summary"] = f"Legacy {retired_token} call."
    _save(claims_path, claims)
    with pytest.raises(gate.ClaimHygieneError):
        gate.verify_claim_evidence_gate(bundle, claims_path)
