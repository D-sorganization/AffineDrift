# Refs #5550
"""Independent verifier for exported Option A IC FK manifests.

``export_ic_fk_manifest`` (in ``ic_grid_a4_thresholds``) writes a manifest whose
``manifest_sha256`` digests the recorded payload. A digest alone cannot catch a
record forged *and* re-digested, so this verifier recomputes every member's
distal-tip position ``p_k_m`` from its recorded state with caller-supplied
forward kinematics, re-checks the canonical grid invariants (cardinality,
separation, strictly increasing amplitudes, single fixture, no RNG), and only
then re-derives the digest. Tip positions are compared with a relative
tolerance (``atol + rtol * |expected|`` per component), never exact equality.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import numpy as np

from src.option_a.ic_grid_a4_thresholds import (
    MAX_IC_COUNT,
    MIN_IC_COUNT,
    SCHEMA_VERSION,
    SEPARATION_TOL,
    STATE_DIM,
    A4ThresholdContractError,
    PlanarTwoLinkKinematics,
    _f64,
    _min_pairwise_separation,
    _scalar,
)

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_REQUIRED_KEYS = frozenset(
    {
        "schema_version",
        "units",
        "state_dim",
        "n_ic",
        "fixture_id",
        "amendment_sha256",
        "single_fixture_only",
        "rng_used",
        "members",
        "manifest_sha256",
    }
)
_MEMBER_KEYS = frozenset({"index", "amplitude_rad", "x0", "p_k_m"})


class ICFKManifestVerificationError(A4ThresholdContractError):
    """Raised when an IC FK manifest record fails independent verification."""


@dataclass(frozen=True)
class ICFKManifestVerificationReport:
    """Result of a successful IC FK manifest verification."""

    fixture_id: str
    n_ic: int
    manifest_sha256: str
    verified: bool
    max_tip_mismatch_m: float


def _require(condition: bool, message: str) -> None:
    """Raise ``ICFKManifestVerificationError`` unless ``condition`` holds."""
    if not condition:
        raise ICFKManifestVerificationError(message)


def _require_header(manifest: Mapping[str, Any]) -> tuple[str, int]:
    """Validate the manifest header fields and return ``(fixture_id, n_ic)``."""
    _require(
        frozenset(manifest) == _REQUIRED_KEYS,
        f"manifest keys must be exactly {sorted(_REQUIRED_KEYS)}, " f"got {sorted(manifest)}",
    )
    _require(
        manifest["schema_version"] == SCHEMA_VERSION,
        f"schema_version must be {SCHEMA_VERSION!r}, got {manifest['schema_version']!r}",
    )
    _require(manifest["units"] == "m", f"units must be 'm', got {manifest['units']!r}")
    _require(
        type(manifest["state_dim"]) is int and manifest["state_dim"] == STATE_DIM,
        f"state_dim must be the int {STATE_DIM}, got {manifest['state_dim']!r}",
    )
    n_ic = manifest["n_ic"]
    _require(
        type(n_ic) is int and MIN_IC_COUNT <= n_ic <= MAX_IC_COUNT,
        f"n_ic must be an int in [{MIN_IC_COUNT}, {MAX_IC_COUNT}], got {n_ic!r}",
    )
    fixture_id = manifest["fixture_id"]
    _require(
        isinstance(fixture_id, str) and bool(fixture_id.strip()),
        "fixture_id must be a non-empty string",
    )
    for name in ("amendment_sha256", "manifest_sha256"):
        value = manifest[name]
        _require(
            isinstance(value, str) and _SHA256_RE.fullmatch(value) is not None,
            f"{name} must be a 64-char lowercase hex SHA-256",
        )
    _require(manifest["single_fixture_only"] is True, "single_fixture_only must be True")
    _require(manifest["rng_used"] is False, "rng_used must be False")
    return fixture_id, n_ic


def _member_arrays(
    member: Any, position: int, kinematics: PlanarTwoLinkKinematics, rtol: float, atol: float
) -> tuple[float, np.ndarray, float]:
    """Validate one member record and recompute its tip position via FK."""
    _require(
        isinstance(member, Mapping) and frozenset(member) == _MEMBER_KEYS,
        f"members[{position}] must be a mapping with keys {sorted(_MEMBER_KEYS)}",
    )
    _require(
        type(member["index"]) is int and member["index"] == position,
        f"members[{position}] index must be the int {position}, " f"got {member['index']!r}",
    )
    amplitude = _scalar(
        member["amplitude_rad"],
        f"members[{position}].amplitude_rad",
        ICFKManifestVerificationError,
    )
    x0 = _f64(member["x0"], (STATE_DIM,), f"members[{position}].x0", ICFKManifestVerificationError)
    recorded = _f64(
        member["p_k_m"], (3,), f"members[{position}].p_k_m", ICFKManifestVerificationError
    )
    expected = kinematics.forward(x0[:2])
    diff = recorded - expected
    _require(
        bool(np.all(np.abs(diff) <= atol + rtol * np.abs(expected))),
        f"members[{position}].p_k_m={recorded.tolist()} is not the FK distal-tip "
        f"{expected.tolist()} in metres from x0={x0.tolist()}",
    )
    return amplitude, x0, float(np.linalg.norm(diff))


def _require_digest(manifest: Mapping[str, Any]) -> None:
    """Re-derive ``manifest_sha256`` over the recorded payload and compare."""
    payload = {k: v for k, v in manifest.items() if k != "manifest_sha256"}
    try:
        raw = json.dumps(payload, sort_keys=True, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ICFKManifestVerificationError(
            f"manifest payload is not JSON-serializable: {exc}"
        ) from exc
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    _require(
        digest == manifest["manifest_sha256"],
        f"manifest_sha256 mismatch: recorded {manifest['manifest_sha256']!r}, "
        f"recomputed {digest!r}",
    )


def verify_ic_fk_manifest(
    manifest: Mapping[str, Any],
    *,
    kinematics: PlanarTwoLinkKinematics,
    rtol: float = 1e-9,
    atol: float = 1e-12,
) -> ICFKManifestVerificationReport:
    """Verify an exported IC FK manifest record against forward kinematics.

    Recomputes every member's ``p_k_m`` from its recorded ``x0`` with
    ``kinematics`` (relative tolerance ``rtol``, absolute floor ``atol``),
    re-checks the canonical grid invariants, and re-derives the manifest
    digest. Any forged, reordered, duplicated, or non-finite record raises
    ``ICFKManifestVerificationError`` instead of verifying.
    """
    _require(isinstance(manifest, Mapping), "manifest must be a mapping")
    _require(
        isinstance(kinematics, PlanarTwoLinkKinematics),
        "kinematics must be PlanarTwoLinkKinematics",
    )
    rtol_f = _scalar(rtol, "rtol", ICFKManifestVerificationError)
    atol_f = _scalar(atol, "atol", ICFKManifestVerificationError)
    _require(rtol_f >= 0.0 and atol_f >= 0.0, "rtol and atol must be non-negative")
    fixture_id, n_ic = _require_header(manifest)
    members = manifest["members"]
    _require(
        isinstance(members, list) and len(members) == n_ic,
        f"members must be a list of length n_ic={n_ic}",
    )
    amplitudes: list[float] = []
    states: list[np.ndarray] = []
    max_mismatch_m = 0.0
    for position, member in enumerate(members):
        amplitude, x0, mismatch_m = _member_arrays(member, position, kinematics, rtol_f, atol_f)
        amplitudes.append(amplitude)
        states.append(x0)
        max_mismatch_m = max(max_mismatch_m, mismatch_m)
    _require(
        bool(np.all(np.diff(np.asarray(amplitudes, dtype=np.float64)) > SEPARATION_TOL)),
        "amplitudes_rad must be strictly increasing in member order",
    )
    _require(
        _min_pairwise_separation(np.vstack(states)) > SEPARATION_TOL,
        "member x0 states must be pairwise separated (duplicate grid points)",
    )
    _require_digest(manifest)
    return ICFKManifestVerificationReport(
        fixture_id=fixture_id,
        n_ic=n_ic,
        manifest_sha256=str(manifest["manifest_sha256"]),
        verified=True,
        max_tip_mismatch_m=max_mismatch_m,
    )
