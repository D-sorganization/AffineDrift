"""The bundle verifier refuses non-finite numbers instead of passing them (#5915).

``abs(recorded - value) > tolerance`` is False whenever a NaN is involved and
whenever the tolerance is infinite, so a declared result that no evidence
backs used to verify. ``json.loads`` accepts the ``NaN``/``Infinity`` tokens
and overflows ``1e400`` to ``inf``, so each could arrive from a bundle on disk.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from scripts.verify_reproducibility_bundle import (
    BundleVerificationError,
    main,
    verify_bundle_dir,
)
from tests.test_reproducibility_bundle_verifier import _art, _bundle, _finalize

EVIDENCE_PATH = "results/metrics.json"


def _write_manifest_text(root: Path, manifest: dict[str, Any], old: str, new: str) -> Path:
    """Write the manifest with one JSON token swapped for raw text ``new``."""
    text = json.dumps(manifest, indent=2)
    assert text.count(old) == 1, f"token {old!r} is not unique in the manifest"
    (root / "bundle_manifest.json").write_text(text.replace(old, new), encoding="utf-8")
    return root


def _with_evidence(root: Path, manifest: dict[str, Any], evidence_text: str) -> Path:
    """Replace the evidence file and re-declare its digest, so only the value is bad."""
    data = evidence_text.encode("utf-8")
    (root / EVIDENCE_PATH).write_bytes(data)
    manifest["artifacts"][1] = _art(EVIDENCE_PATH, data, "result")
    return _finalize(root, manifest)


NON_FINITE_TOKENS = ["NaN", "Infinity", "-Infinity", "1e400", "-1e400"]


@pytest.mark.parametrize("token", NON_FINITE_TOKENS)
def test_non_finite_declared_value_is_refused(tmp_path: Path, token: str) -> None:
    root, manifest = _bundle(tmp_path)
    manifest["declared_results"][0]["value"] = 987654321.25
    with pytest.raises(BundleVerificationError, match="finite|non-finite"):
        verify_bundle_dir(_write_manifest_text(root, manifest, "987654321.25", token))


@pytest.mark.parametrize("token", ["NaN", "Infinity", "1e400"])
def test_non_finite_tolerance_cannot_absorb_a_drifted_result(tmp_path: Path, token: str) -> None:
    root, manifest = _bundle(tmp_path)
    manifest["declared_results"][0]["value"] = 1e300
    manifest["declared_results"][0]["absolute_tolerance"] = 987654321.25
    with pytest.raises(BundleVerificationError, match="finite|non-finite"):
        verify_bundle_dir(_write_manifest_text(root, manifest, "987654321.25", token))


@pytest.mark.parametrize("token", NON_FINITE_TOKENS)
def test_non_finite_evidence_value_is_refused(tmp_path: Path, token: str) -> None:
    root, manifest = _bundle(tmp_path)
    with pytest.raises(BundleVerificationError, match="finite|non-finite"):
        verify_bundle_dir(_with_evidence(root, manifest, f'{{"peak_force_n": {token}}}'))


def test_non_finite_token_outside_the_checked_key_is_refused(tmp_path: Path) -> None:
    root, manifest = _bundle(tmp_path)
    evidence = '{"peak_force_n": 12.5, "unchecked": NaN}'
    with pytest.raises(BundleVerificationError, match="non-finite"):
        verify_bundle_dir(_with_evidence(root, manifest, evidence))


@pytest.mark.parametrize("where", ["manifest", "evidence"])
def test_integer_too_large_for_a_float_is_refused_not_crashed(
    tmp_path: Path, where: str, capsys: pytest.CaptureFixture[str]
) -> None:
    root, manifest = _bundle(tmp_path)
    huge = "1" + "0" * 400
    if where == "manifest":
        manifest["declared_results"][0]["value"] = 987654321
        bundle = _write_manifest_text(root, manifest, "987654321", huge)
    else:
        bundle = _with_evidence(root, manifest, f'{{"peak_force_n": {huge}}}')
    with pytest.raises(BundleVerificationError, match="finite"):
        verify_bundle_dir(bundle)
    assert main([str(bundle)]) == 1
    assert "ERROR:" in capsys.readouterr().err


def test_finite_extremes_and_integer_evidence_still_verify(tmp_path: Path) -> None:
    root, manifest = _bundle(tmp_path)
    manifest["declared_results"][0].update(value=-1.5e300, absolute_tolerance=0)
    bundle = _with_evidence(root, manifest, '{"peak_force_n": -1.5e300}')
    assert verify_bundle_dir(bundle).results_checked == 1
    manifest["declared_results"][0].update(value=12, absolute_tolerance=1e-12)
    assert verify_bundle_dir(_with_evidence(root, manifest, '{"peak_force_n": 12}'))
