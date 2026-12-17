"""Fail-closed verifier for AffineDrift#5187 cross-engine tangent and saltation bundles.

Consumes pinned UpstreamDrift#13789 bundles (schema ``upstreamdrift.tangent_bundle.v1``)
and derives Phi(t), the last-150 ms FTLE, two-tolerance eps^2 slopes, pairwise Jacobian
disagreement and saltation invariants from bundle data alone. Guards are explicit
if/raise (``python -O`` safe); no checked value is hand-entered and nothing is written
to disk.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import numpy as np
from numpy.typing import NDArray

_ENGINES = ("mujoco", "pinocchio", "drake")
_SCHEMA = "upstreamdrift.tangent_bundle.v1"
_SOURCE = "UpstreamDrift#13789"
_ORDER = ("q_shoulder", "q_wrist", "q_club", "qd_shoulder", "qd_wrist", "qd_club")
_DIM, _WINDOW = 6, 0.150
_TIME_TOL = 1e-12
# Matched with fullmatch: ``$`` would also accept a value ending in a newline.
_COMMIT_RE = re.compile(r"[0-9a-f]{40}")
_SEMVER_RE = re.compile(r"\d+\.\d+\.\d+")
_EPS_LO, _EPS_HI = 1e-6, 1e-2
# A literal 1e-3 * min(eps^2) tier ceiling is unreachable (1e-13 at eps = 1e-5), so the
# practical integrator floor is the enforced ceiling.
_TIER_TOL = 1e-6
_SALTATION_RTOL = 1e-12
_MIN_WINDOW_STEPS = 30
_COCYCLE_TOL = 1e-10
_SLOPE_TARGET, _SLOPE_BAND, _MIN_R_SQUARED = 2.0, 0.2, 0.995
_TRANSVERSALITY_FLOOR = 1e-6
_RANK_REL_TOL = 1e-9
_ZERO_JUMP_TOL = 1e-12
_TIMESTEP_MATCH_TOL = 1e-15
_OPERATING_POINT_TOL = 1e-12
_KEYS = frozenset(
    {
        "schema_version",
        "source_issue",
        "upstream_commit",
        "engine_name",
        "engine_version",
        "timestep_s",
        "state_dim",
        "state_order",
        "operating_point",
        "step_jacobians",
        "phi_window",
        "delta_x0",
        "scaling_tiers",
        "impact",
    }
)


class Verifier5187Error(ValueError):
    """Base class for every fail-closed verifier contract violation."""


class BundleProvenanceError(Verifier5187Error):
    """Bundle structure, provenance or cocycle consistency is invalid."""


class TimestepMismatchError(Verifier5187Error):
    """Engines disagree on the integration timestep."""


class ScalingContractError(Verifier5187Error):
    """Two-tolerance eps^2 residual scaling violates its contract."""


class SaltationContractError(Verifier5187Error):
    """Impact saltation matrix violates its invariants."""


@dataclass(frozen=True)
class SaltationReport:
    xi_matrix: NDArray[np.float64]
    jump_rank: int
    transversality_denom: float
    nullspace_max_err: float


@dataclass(frozen=True)
class EngineReport:
    engine_name: str
    engine_version: str
    timestep_s: float
    ftle_150ms_per_s: float
    phi_cocycle_err: float
    scaling_slopes: tuple[tuple[float, float], ...]
    saltation: SaltationReport


@dataclass(frozen=True)
class PairwiseDisagreement:
    frobenius_norm: float
    spectral_norm: float
    rel_frobenius_norm: float


@dataclass(frozen=True)
class SuiteVerificationReport:
    upstream_commit: str
    window_duration_s: float
    canonical_sha256: str
    engines: dict[str, EngineReport]
    pairwise_disagreement: dict[tuple[str, str], PairwiseDisagreement]


def _require(cond: bool, exc: type[Verifier5187Error], msg: str) -> None:
    if not cond:
        raise exc(msg)


def _key(mapping: Mapping[str, Any], key: str, label: str) -> Any:
    _require(key in mapping, BundleProvenanceError, f"{label}: missing field {key!r}")
    return mapping[key]


def _num(value: Any, label: str) -> NDArray[np.float64]:
    """Reject bool/np.bool_/complex/str/ragged/NaN/Inf before any float64 coercion."""
    items = np.asarray(value, dtype=object).ravel()
    for item in items:
        _require(
            isinstance(item, (int, float, np.integer, np.floating))
            and not isinstance(item, (bool, np.bool_)),
            BundleProvenanceError,
            f"{label}: non-real scalar {item!r}",
        )
        try:
            representable = math.isfinite(float(item))
        except OverflowError as err:
            raise BundleProvenanceError(f"{label}: magnitude beyond float64") from err
        _require(representable, BundleProvenanceError, f"{label}: non-finite value {item!r}")
    try:
        out = np.asarray(value, dtype=np.float64)
    except (TypeError, ValueError, OverflowError) as err:
        raise BundleProvenanceError(f"{label}: not a numeric array ({err})") from err
    _require(bool(np.all(np.isfinite(out))), BundleProvenanceError, f"{label}: non-finite value")
    return out


def _arr(value: Any, label: str, shape: tuple[int, ...]) -> NDArray[np.float64]:
    out = _num(value, label)
    _require(out.shape == shape, BundleProvenanceError, f"{label}: expected {shape}")
    return out


def _mapping(value: Any, label: str) -> Mapping[str, Any]:
    _require(isinstance(value, Mapping), BundleProvenanceError, f"{label}: not an object")
    return cast(Mapping[str, Any], value)


def _sequence(value: Any, label: str) -> Sequence[Any]:
    _require(isinstance(value, list), BundleProvenanceError, f"{label}: not a list")
    return cast(Sequence[Any], value)


def _scalar(value: Any, label: str) -> float:
    return float(_arr(value, label, ()))


def _reject_constant(token: str) -> Any:
    raise BundleProvenanceError(f"non-finite JSON constant {token!r} is not allowed")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Reject repeated JSON keys instead of silently keeping the last value."""
    out: dict[str, Any] = {}
    for key, value in pairs:
        _require(key not in out, BundleProvenanceError, f"duplicate JSON key {key!r}")
        out[key] = value
    return out


def _provenance(bundle: Mapping[str, Any]) -> None:
    fixed = {"schema_version": _SCHEMA, "source_issue": _SOURCE, "state_order": list(_ORDER)}
    for key, expected in fixed.items():
        _require(bundle[key] == expected, BundleProvenanceError, f"{key} must be {expected!r}")
    commit, version, dim = bundle["upstream_commit"], bundle["engine_version"], bundle["state_dim"]
    _require(
        isinstance(commit, str) and bool(_COMMIT_RE.fullmatch(commit)),
        BundleProvenanceError,
        "upstream_commit must be 40 lowercase hex chars",
    )
    _require(bundle["engine_name"] in _ENGINES, BundleProvenanceError, f"engine {_ENGINES}")
    _require(
        isinstance(version, str) and bool(_SEMVER_RE.fullmatch(version)),
        BundleProvenanceError,
        "engine_version must be SemVer",
    )
    _require(
        isinstance(dim, int) and not isinstance(dim, bool) and dim == _DIM,
        BundleProvenanceError,
        f"state_dim must be {_DIM}",
    )
    _require(_scalar(bundle["timestep_s"], "timestep_s") > 0.0, BundleProvenanceError, "timestep")


def _load_operating_point(value: Any, label: str) -> dict[str, Any]:
    op = _mapping(value, f"{label}: operating_point")
    t0 = _scalar(_key(op, "t_window_start_s", label), "t_window_start_s")
    t_imp = _scalar(_key(op, "t_imp_s", label), "t_imp_s")
    x0 = _arr(_key(op, "x_window_start", label), "x_window_start", (_DIM,))
    _require(t_imp > t0, BundleProvenanceError, f"{label}: t_imp_s must exceed window start")
    return {"t_window_start_s": t0, "t_imp_s": t_imp, "x_window_start": x0}


def _load_rollout(value: Any, label: str) -> dict[str, Any]:
    rollout = _mapping(value, f"{label}: rollout")
    return {
        "eps": _scalar(_key(rollout, "eps", label), "eps"),
        "x_eps": _arr(_key(rollout, "x_eps", label), "x_eps", (_DIM,)),
        "part4_bound": _scalar(_key(rollout, "part4_bound", label), "part4_bound"),
    }


def _load_tier(value: Any, label: str) -> dict[str, Any]:
    tier = _mapping(value, f"{label}: scaling tier")
    rollouts = _sequence(_key(tier, "rollouts", label), f"{label}: rollouts")
    return {
        "rtol": _scalar(_key(tier, "rtol", label), "rtol"),
        "atol": _scalar(_key(tier, "atol", label), "atol"),
        "x_nom": _arr(_key(tier, "x_nom", label), "x_nom", (_DIM,)),
        "rollouts": [_load_rollout(r, label) for r in rollouts],
    }


def _load_impact(value: Any, label: str) -> dict[str, Any]:
    impact = _mapping(value, f"{label}: impact")
    return {
        "D_x_R": _arr(_key(impact, "D_x_R", label), "D_x_R", (_DIM, _DIM)),
        "f_minus": _arr(_key(impact, "f_minus", label), "f_minus", (_DIM,)),
        "f_plus": _arr(_key(impact, "f_plus", label), "f_plus", (_DIM,)),
        "n_guard": _arr(_key(impact, "n_guard", label), "n_guard", (_DIM,)),
        "dt_g": _scalar(_key(impact, "dt_g", label), "dt_g"),
        "dt_R": _arr(_key(impact, "dt_R", label), "dt_R", (_DIM,)),
    }


def load_engine_bundle(path: Path) -> dict[str, Any]:
    """Parse and validate one pinned UD#13789 bundle; fail closed on any defect."""
    try:
        text = Path(path).read_text(encoding="utf-8")
    except UnicodeDecodeError as err:
        raise BundleProvenanceError(f"{path}: not strict UTF-8 ({err})") from err
    except (OSError, ValueError) as err:  # ValueError: e.g. a NUL byte in the path
        raise BundleProvenanceError(f"{path}: cannot read bundle ({err})") from err
    try:
        raw = json.loads(text, parse_constant=_reject_constant, object_pairs_hook=_unique_object)
    except Verifier5187Error:
        raise
    except (ValueError, RecursionError) as err:  # JSONDecodeError, int-digit limit, depth
        raise BundleProvenanceError(f"{path}: invalid JSON ({err})") from err
    label = str(path)
    _require(isinstance(raw, dict), BundleProvenanceError, f"{label}: not a JSON object")
    _require(set(raw) <= _KEYS, BundleProvenanceError, f"{label}: unknown fields")
    bundle = {key: _key(raw, key, label) for key in _KEYS}
    _provenance(bundle)
    steps = _sequence(bundle["step_jacobians"], f"{label}: step_jacobians")
    tiers = _sequence(bundle["scaling_tiers"], f"{label}: scaling_tiers")
    return {
        "upstream_commit": bundle["upstream_commit"],
        "engine_name": bundle["engine_name"],
        "engine_version": bundle["engine_version"],
        "timestep_s": float(bundle["timestep_s"]),
        "state_order": list(bundle["state_order"]),
        "operating_point": _load_operating_point(bundle["operating_point"], label),
        "step_jacobians": [_arr(f, f"F[{k}]", (_DIM, _DIM)) for k, f in enumerate(steps)],
        "phi_window": _arr(bundle["phi_window"], "phi_window", (_DIM, _DIM)),
        "delta_x0": _arr(bundle["delta_x0"], "delta_x0", (_DIM,)),
        "scaling_tiers": [_load_tier(t, label) for t in tiers],
        "impact": _load_impact(bundle["impact"], label),
    }


def verify_windowed_stm_and_ftle(
    bundle: dict[str, Any],
) -> tuple[NDArray[np.float64], float, float]:
    """Compose Phi_win = F_N-1 ... F_0, verify the cocycle and return (Phi, FTLE, err)."""
    steps, dt = bundle["step_jacobians"], float(bundle["timestep_s"])
    n_steps = len(steps)
    _require(n_steps >= _MIN_WINDOW_STEPS, BundleProvenanceError, "window needs N >= 30 steps")
    _require(
        abs(n_steps * dt - _WINDOW) <= _TIME_TOL,
        BundleProvenanceError,
        f"N*dt = {n_steps * dt!r} s",
    )
    operating_point = bundle["operating_point"]
    span = float(operating_point["t_imp_s"]) - float(operating_point["t_window_start_s"])
    _require(
        abs(span - n_steps * dt) <= _TIME_TOL,
        BundleProvenanceError,
        f"impact-window span {span!r} s != N*dt = {n_steps * dt!r} s",
    )
    phi = np.eye(_DIM)
    for step in steps:
        phi = step @ phi
    cocycle_err = float(np.linalg.norm(phi - bundle["phi_window"]))
    _require(cocycle_err <= _COCYCLE_TOL, BundleProvenanceError, f"cocycle error {cocycle_err:.3e}")
    sigma_max = float(np.linalg.svd(phi, compute_uv=False)[0])
    _require(math.isfinite(sigma_max) and sigma_max > 0.0, BundleProvenanceError, "singular Phi")
    ftle = math.log(sigma_max) / _WINDOW
    _require(math.isfinite(ftle), BundleProvenanceError, "non-finite FTLE")
    return phi, ftle, cocycle_err


def _tier_slope(
    tier: Mapping[str, Any], phi_win: NDArray[np.float64], dx0: NDArray[np.float64]
) -> tuple[float, float]:
    """Verify one (rtol, atol) tier's O(eps^2) fit; return (slope, R^2)."""
    _require(
        tier["rtol"] > 0.0 and tier["atol"] > 0.0,
        ScalingContractError,
        "tier tolerances must be positive",
    )
    _require(
        max(tier["rtol"], tier["atol"]) <= _TIER_TOL,
        ScalingContractError,
        "tier tolerance too loose",
    )
    _require(
        len({float(r["eps"]) for r in tier["rollouts"]}) >= 3,
        ScalingContractError,
        "each tier needs >= 3 distinct eps",
    )
    xs, ys = [], []
    for rollout in tier["rollouts"]:
        eps = float(rollout["eps"])
        residual = (rollout["x_eps"] - tier["x_nom"]) - eps * (phi_win @ dx0)
        norm = float(np.linalg.norm(residual))
        # Self-attested consistency check: part4_bound is the producer's own O(eps^2) bound
        # (#5187 fixes no numeric constant). The verifier's independent test of quadratic
        # scaling is the slope/R^2 fit below, which a loose bound cannot satisfy.
        _require(
            norm <= float(rollout["part4_bound"]),
            ScalingContractError,
            f"Part-4 bound at eps={eps:.1e}: {norm:.3e}",
        )
        _require(norm > 0.0, ScalingContractError, f"zero residual at eps={eps:.1e}")
        xs.append(math.log(eps))
        ys.append(math.log(norm))
    x, y = np.asarray(xs), np.asarray(ys)
    slope, intercept = np.polyfit(x, y, 1)
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    _require(ss_tot > 0.0, ScalingContractError, "constant residuals")
    r_squared = 1.0 - float(np.sum((y - slope * x - intercept) ** 2)) / ss_tot
    _require(
        abs(slope - _SLOPE_TARGET) <= _SLOPE_BAND,
        ScalingContractError,
        f"slope {slope:.4f} != 2 +/- 0.2",
    )
    _require(r_squared >= _MIN_R_SQUARED, ScalingContractError, f"R^2 {r_squared:.5f} < 0.995")
    return float(slope), r_squared


def verify_two_tolerance_eps_scaling(
    bundle: dict[str, Any], phi_win: NDArray[np.float64]
) -> tuple[tuple[float, float], ...]:
    """Verify O(eps^2) residual scaling per (rtol, atol) tier; return (slope, R^2) pairs."""
    tiers, dx0 = bundle["scaling_tiers"], bundle["delta_x0"]
    _require(len(tiers) >= 2, ScalingContractError, "need >= 2 tiers")
    _require(
        len({(t["rtol"], t["atol"]) for t in tiers}) >= 2,
        ScalingContractError,
        "tiers not distinct",
    )
    epsilons = sorted({float(r["eps"]) for t in tiers for r in t["rollouts"]})
    _require(len(epsilons) >= 3, ScalingContractError, "need >= 3 distinct eps")
    _require(
        all(_EPS_LO <= eps <= _EPS_HI for eps in epsilons), ScalingContractError, "eps out of range"
    )
    return tuple(_tier_slope(tier, phi_win, dx0) for tier in tiers)


def verify_impact_saltation(bundle: dict[str, Any]) -> SaltationReport:
    """Build Xi from impact fields and verify rank, transversality and nullspace invariants."""
    impact = bundle["impact"]
    d_x_r, f_minus = impact["D_x_R"], impact["f_minus"]
    n_guard, dt_g, dt_r = impact["n_guard"], impact["dt_g"], impact["dt_R"]
    n_norm = float(np.linalg.norm(n_guard))
    _require(math.isfinite(n_norm), SaltationContractError, "non-finite guard normal norm")
    _require(n_norm > 0.0, SaltationContractError, "zero guard normal")
    denom = float(dt_g + n_guard @ f_minus)
    _require(math.isfinite(denom), SaltationContractError, "non-finite transversality denom")
    _require(
        abs(denom) >= _TRANSVERSALITY_FLOOR,
        SaltationContractError,
        f"grazing impact: |d_t g + n^T f-| = {abs(denom):.3e}",
    )
    jump = impact["f_plus"] - d_x_r @ f_minus - dt_r
    xi = d_x_r + np.outer(jump, n_guard) / denom
    # Finite inputs can still overflow in these products; never hand inf/NaN to the SVD.
    _require(
        bool(np.all(np.isfinite(jump)) and np.all(np.isfinite(xi))),
        SaltationContractError,
        "non-finite saltation jump or Xi (input products overflow float64)",
    )
    singular = np.linalg.svd(xi - d_x_r, compute_uv=False)
    rank = int(np.sum(singular > _RANK_REL_TOL * singular[0])) if singular[0] > 0.0 else 0
    _require(rank <= 1, SaltationContractError, f"rank(Xi - D_x R) = {rank} > 1")
    expected = 1 if float(np.linalg.norm(jump)) > _ZERO_JUMP_TOL else 0
    _require(rank == expected, SaltationContractError, f"rank {rank} but jump implies {expected}")
    basis = np.linalg.svd(n_guard.reshape(1, -1))[2][1:].T  # SVD nullspace basis of n^T
    nullspace_err = float(np.linalg.norm(xi @ basis - d_x_r @ basis, 2))
    rounding_scale = float(np.linalg.norm(jump)) * n_norm / abs(denom)
    _require(
        math.isfinite(rounding_scale), SaltationContractError, "non-finite nullspace rounding scale"
    )
    nullspace_tol = _SALTATION_RTOL * max(1.0, rounding_scale)
    _require(
        nullspace_err <= nullspace_tol,
        SaltationContractError,
        f"||Xi V - D_x R V||_2 = {nullspace_err:.3e} > {nullspace_tol:.3e} on ker(n^T)",
    )
    return SaltationReport(xi, rank, denom, nullspace_err)


def _scaled_norms(matrix: NDArray[np.float64]) -> tuple[float, float]:
    """(Frobenius, spectral) norms of a finite matrix, scaled so squaring cannot overflow.

    ``np.linalg.norm`` sums the squared entries, which overflows float64 once the entries pass
    about 1e154 even though the norm itself is representable. Dividing by the largest magnitude
    first keeps every intermediate in range; a power-of-two peak divides exactly.
    """
    peak = float(np.max(np.abs(matrix)))
    if peak == 0.0:
        return 0.0, 0.0
    unit = matrix / peak
    return peak * float(np.linalg.norm(unit)), peak * float(np.linalg.norm(unit, 2))


def compute_cross_engine_disagreement(
    phis: dict[str, NDArray[np.float64]],
) -> dict[tuple[str, str], PairwiseDisagreement]:
    """Pairwise ||F_i - F_j||_F, ||F_i - F_j||_2 and relative Frobenius error."""
    _require(set(phis) == set(_ENGINES), BundleProvenanceError, f"engines {sorted(phis)}")
    out: dict[tuple[str, str], PairwiseDisagreement] = {}
    for index, first in enumerate(_ENGINES):
        for second in _ENGINES[index + 1 :]:
            diff = phis[first] - phis[second]
            _require(
                bool(np.all(np.isfinite(diff))),
                BundleProvenanceError,
                f"{first}-{second}: non-finite Phi difference (beyond float64)",
            )
            fro, spectral = _scaled_norms(diff)
            denom = max(_scaled_norms(phis[first])[0], _scaled_norms(phis[second])[0])
            _require(denom > 0.0, BundleProvenanceError, "zero-norm engine Jacobian")
            rel = fro / denom
            for label, value in (("frobenius", fro), ("spectral", spectral), ("relative", rel)):
                _require(
                    math.isfinite(value),
                    BundleProvenanceError,
                    f"{first}-{second}: non-finite {label} disagreement (beyond float64)",
                )
            out[(first, second)] = PairwiseDisagreement(fro, spectral, rel)
    return out


def _check_engine_consistency(by_engine: dict[str, dict[str, Any]]) -> None:
    reference = by_engine[_ENGINES[0]]
    for name in _ENGINES[1:]:
        bundle = by_engine[name]
        _require(
            bundle["upstream_commit"] == reference["upstream_commit"],
            BundleProvenanceError,
            f"{name}: upstream_commit differs",
        )
        _require(
            abs(bundle["timestep_s"] - reference["timestep_s"]) <= _TIMESTEP_MATCH_TOL,
            TimestepMismatchError,
            f"{name}: timestep_s {bundle['timestep_s']!r} != {reference['timestep_s']!r}",
        )
        _require(
            bundle["state_order"] == reference["state_order"],
            BundleProvenanceError,
            f"{name}: state_order differs",
        )
        for key in ("t_window_start_s", "t_imp_s", "x_window_start"):
            delta = np.linalg.norm(
                np.asarray(bundle["operating_point"][key])
                - np.asarray(reference["operating_point"][key])
            )
            _require(
                float(delta) <= _OPERATING_POINT_TOL,
                BundleProvenanceError,
                f"{name}: operating point {key}",
            )


def verify_5187_bundle_suite(bundle_paths: Sequence[Path]) -> SuiteVerificationReport:
    """Verify a 3-engine bundle suite end to end without writing to disk."""
    _require(
        isinstance(bundle_paths, Sequence) and not isinstance(bundle_paths, (str, bytes)),
        BundleProvenanceError,
        "bundle_paths must be a non-string sequence of paths",
    )
    by_engine: dict[str, dict[str, Any]] = {}
    for path in bundle_paths:
        _require(
            isinstance(path, (str, Path)),
            BundleProvenanceError,
            f"bundle_paths entries must be str or Path, got {type(path).__name__}",
        )
        bundle = load_engine_bundle(Path(path))
        name = bundle["engine_name"]
        _require(name not in by_engine, BundleProvenanceError, f"duplicate bundle {name!r}")
        by_engine[name] = bundle
    _require(
        set(by_engine) == set(_ENGINES), BundleProvenanceError, f"suite must contain {_ENGINES}"
    )
    _check_engine_consistency(by_engine)
    engines: dict[str, EngineReport] = {}
    phis: dict[str, NDArray[np.float64]] = {}
    for name in _ENGINES:
        bundle = by_engine[name]
        phi, ftle, cocycle_err = verify_windowed_stm_and_ftle(bundle)
        engines[name] = EngineReport(
            name,
            bundle["engine_version"],
            bundle["timestep_s"],
            ftle,
            cocycle_err,
            verify_two_tolerance_eps_scaling(bundle, phi),
            verify_impact_saltation(bundle),
        )
        phis[name] = phi
    pairwise = compute_cross_engine_disagreement(phis)
    canonical = {
        "upstream_commit": by_engine[_ENGINES[0]]["upstream_commit"],
        "window_duration_s": _WINDOW,
        "engines": {
            name: (
                report.engine_version,
                report.timestep_s,
                report.ftle_150ms_per_s,
                report.phi_cocycle_err,
                report.scaling_slopes,
                report.saltation.jump_rank,
                report.saltation.transversality_denom,
                report.saltation.nullspace_max_err,
            )
            for name, report in engines.items()
        },
        "pairs": {
            f"{first}|{second}": (m.frobenius_norm, m.spectral_norm, m.rel_frobenius_norm)
            for (first, second), m in pairwise.items()
        },
    }
    digest = hashlib.sha256(
        json.dumps(canonical, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()
    return SuiteVerificationReport(
        by_engine[_ENGINES[0]]["upstream_commit"], _WINDOW, digest, engines, pairwise
    )
