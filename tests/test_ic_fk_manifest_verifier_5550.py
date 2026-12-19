# Refs #5550
"""Slice 2932 of #5550: independent verifier for exported IC FK manifests."""

from __future__ import annotations

import copy
from typing import Any, cast

import numpy as np
import pytest

from src.option_a.ic_fk_manifest_verifier import (
    ICFKManifestVerificationError,
    verify_ic_fk_manifest,
)
from src.option_a.ic_grid_a4_thresholds import (
    PlanarTwoLinkKinematics,
    build_canonical_ic_grid,
    export_ic_fk_manifest,
)

pytestmark = pytest.mark.unit

_AMENDMENT_SHA256 = "a" * 64


def _manifest() -> dict[str, Any]:
    amps = np.linspace(-0.09, 0.09, 12, dtype=np.float64)
    grid = build_canonical_ic_grid(
        fixture_id="fixture_opt_a_01",
        x_nominal=np.array([0.10, -0.10, 0.0, 0.0]),
        unit_direction=np.array([0.6, 0.8, 0.0, 0.0]),
        amplitudes_rad=amps,
        lower_bounds=np.array([-0.30, -0.30, -0.50, -0.50]),
        upper_bounds=np.array([0.30, 0.30, 0.50, 0.50]),
        recovery_threshold_rad=0.15,
    )
    kin = PlanarTwoLinkKinematics(link1_m=0.45, link2_m=0.55)
    return export_ic_fk_manifest(grid=grid, kinematics=kin, amendment_sha256=_AMENDMENT_SHA256)


def _kin() -> PlanarTwoLinkKinematics:
    return PlanarTwoLinkKinematics(link1_m=0.45, link2_m=0.55)


def test_exported_manifest_verifies_and_recomputes_tip_positions() -> None:
    manifest = _manifest()
    report = verify_ic_fk_manifest(manifest, kinematics=_kin())
    assert report.verified is True
    assert report.fixture_id == "fixture_opt_a_01"
    assert report.n_ic == 12
    assert report.manifest_sha256 == manifest["manifest_sha256"]
    assert report.max_tip_mismatch_m == 0.0


def test_forged_tip_position_is_rejected_even_with_recomputed_digest() -> None:
    """A forged p_k fails FK recomputation, not only the digest check."""
    manifest = _manifest()
    forged = copy.deepcopy(manifest)
    forged["members"][3]["p_k_m"][0] = float(forged["members"][3]["p_k_m"][0]) + 0.01
    import hashlib
    import json

    payload = {k: v for k, v in forged.items() if k != "manifest_sha256"}
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    forged["manifest_sha256"] = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    with pytest.raises(ICFKManifestVerificationError, match="p_k_m"):
        verify_ic_fk_manifest(forged, kinematics=_kin())


@pytest.mark.parametrize(
    "mutate",
    [
        lambda m: m["members"][0].update(p_k_m=[0.0, 0.0, 0.0]),
        lambda m: m.update(manifest_sha256="b" * 64),
        lambda m: m.update(rng_used=True),
        lambda m: m.update(single_fixture_only=False),
        lambda m: m.update(n_ic=11),
        lambda m: m.update(schema_version="affinedrift.option-a-ic-fk-grid/v2"),
        lambda m: m.update(units="rad"),
        lambda m: m["members"].pop(),
        lambda m: m["members"][2].update(index=7),
        lambda m: m["members"][1].update(amplitude_rad=m["members"][0]["amplitude_rad"]),
        lambda m: m["members"][0].update(x0=[0.0, 0.0, 0.0]),
        lambda m: m.pop("fixture_id"),
    ],
    ids=[
        "tip_zeroed",
        "digest_forged",
        "rng_used",
        "not_single_fixture",
        "n_ic_mismatch",
        "schema_version",
        "units",
        "member_dropped",
        "index_forged",
        "amplitude_not_increasing",
        "x0_wrong_shape",
        "missing_fixture_id",
    ],
)
def test_forged_manifest_records_are_rejected(mutate: Any) -> None:
    manifest = _manifest()
    mutate(manifest)
    with pytest.raises(ICFKManifestVerificationError):
        verify_ic_fk_manifest(manifest, kinematics=_kin())


@pytest.mark.parametrize("bad_value", [float("nan"), float("inf"), True, "0.1", None], ids=repr)
def test_non_finite_or_bool_member_numbers_are_rejected(bad_value: Any) -> None:
    manifest = _manifest()
    manifest["members"][0]["amplitude_rad"] = bad_value
    with pytest.raises(ICFKManifestVerificationError):
        verify_ic_fk_manifest(manifest, kinematics=_kin())
    manifest = _manifest()
    manifest["members"][0]["x0"][1] = bad_value
    with pytest.raises(ICFKManifestVerificationError):
        verify_ic_fk_manifest(manifest, kinematics=_kin())


@pytest.mark.parametrize("bad_count", [True, 12.0, "12"], ids=repr)
def test_non_int_counts_are_rejected(bad_count: Any) -> None:
    manifest = _manifest()
    manifest["n_ic"] = bad_count
    with pytest.raises(ICFKManifestVerificationError):
        verify_ic_fk_manifest(manifest, kinematics=_kin())


def test_wrong_kinematics_link_lengths_are_rejected() -> None:
    manifest = _manifest()
    wrong = PlanarTwoLinkKinematics(link1_m=0.50, link2_m=0.55)
    with pytest.raises(ICFKManifestVerificationError, match="p_k_m"):
        verify_ic_fk_manifest(manifest, kinematics=wrong)


def test_tip_mismatch_uses_relative_tolerance() -> None:
    import hashlib
    import json

    manifest = _manifest()
    manifest["members"][0]["p_k_m"][1] = float(manifest["members"][0]["p_k_m"][1]) * (1.0 + 1e-10)
    payload = {k: v for k, v in manifest.items() if k != "manifest_sha256"}
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    manifest["manifest_sha256"] = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    report = verify_ic_fk_manifest(manifest, kinematics=_kin(), rtol=1e-9, atol=0.0)
    assert report.verified is True
    assert 0.0 < report.max_tip_mismatch_m < 1e-9


@pytest.mark.parametrize("bad_tol", [float("nan"), float("inf"), -1e-9, True, "1e-9"], ids=repr)
def test_invalid_tolerances_are_rejected(bad_tol: Any) -> None:
    with pytest.raises(ICFKManifestVerificationError):
        verify_ic_fk_manifest(_manifest(), kinematics=_kin(), rtol=cast(Any, bad_tol))
    with pytest.raises(ICFKManifestVerificationError):
        verify_ic_fk_manifest(_manifest(), kinematics=_kin(), atol=cast(Any, bad_tol))


def test_non_mapping_manifest_and_non_kinematics_fail_closed() -> None:
    with pytest.raises(ICFKManifestVerificationError):
        verify_ic_fk_manifest(cast(Any, ["not", "a", "mapping"]), kinematics=_kin())
    with pytest.raises(ICFKManifestVerificationError):
        verify_ic_fk_manifest(_manifest(), kinematics=cast(Any, object()))
