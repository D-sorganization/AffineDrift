"""Failing-first TDD suite for AffineDrift#5187 (cross-engine tangent & saltation verifier)."""

from __future__ import annotations

import json
import math
import warnings
from pathlib import Path
from typing import Any, cast

import numpy as np
import pytest
from numpy.typing import NDArray
from scipy.integrate import solve_ivp

from scripts.verify_5187_tangent_worked_example import (
    BundleProvenanceError,
    SaltationContractError,
    ScalingContractError,
    TimestepMismatchError,
    verify_5187_bundle_suite,
)

STATE_ORDER = ["q_shoulder", "q_wrist", "q_club", "qd_shoulder", "qd_wrist", "qd_club"]
COMMIT_SHA = "a" * 40


def _rhs(t: float, x: NDArray[np.float64], scale: float = 1.0) -> NDArray[np.float64]:
    q, qd = x[:3], x[3:]
    # Smoothly coupled 3DOF nonlinear swing surrogate (deterministic float64)
    qdd = np.array(
        [
            scale * (18.0 - 2.5 * np.sin(q[0]) - 0.6 * q[1] * qd[2]),
            scale * (26.0 - 3.1 * np.sin(q[0] + q[1]) + 0.8 * q[2] * qd[0]),
            scale * (34.0 - 1.9 * np.cos(q[2]) - 0.5 * qd[1] ** 2 * 1e-2),
        ],
        dtype=np.float64,
    )
    return np.concatenate([qd, qdd])


def _jac_rhs(t: float, x: NDArray[np.float64], scale: float = 1.0) -> NDArray[np.float64]:
    """Exact analytic Jacobian df/dx for the 3DOF swing surrogate."""
    q, qd = x[:3], x[3:]
    A = np.zeros((6, 6), dtype=np.float64)
    A[:3, 3:] = np.eye(3, dtype=np.float64)
    A[3, 0] = -2.5 * scale * np.cos(q[0])
    A[3, 1] = -0.6 * scale * qd[2]
    A[3, 5] = -0.6 * scale * q[1]
    c01 = np.cos(q[0] + q[1])
    A[4, 0] = -3.1 * scale * c01
    A[4, 1] = -3.1 * scale * c01
    A[4, 2] = 0.8 * scale * qd[0]
    A[4, 3] = 0.8 * scale * q[2]
    A[5, 2] = 1.9 * scale * np.sin(q[2])
    A[5, 4] = -1.0e-2 * scale * qd[1]
    return A


def _build_bundle(
    engine_name: str,
    engine_version: str,
    *,
    dt: float = 0.005,
    scale: float = 1.0,
) -> dict[str, object]:
    """Generate a deterministic, self-consistent UD#13789-style bundle without mocks."""
    t0, t_imp = 0.090, 0.240
    n_steps = int(round((t_imp - t0) / dt))
    x0 = np.array([0.15, -0.25, -0.40, 2.0, 3.0, 4.5], dtype=np.float64)
    dx0 = np.array([0.4, -0.3, 0.5, 0.2, -0.4, 0.5], dtype=np.float64)
    dx0 /= np.linalg.norm(dx0)

    def aug_rhs(t: float, y: NDArray[np.float64]) -> NDArray[np.float64]:
        x, phi = y[:6], y[6:].reshape(6, 6)
        return np.concatenate([_rhs(t, x, scale), (_jac_rhs(t, x, scale) @ phi).reshape(-1)])

    step_jacs: list[list[list[float]]] = []
    x_curr = x0.copy()
    phi_total = np.eye(6, dtype=np.float64)
    for k in range(n_steps):
        tk = t0 + k * dt
        sol = solve_ivp(
            aug_rhs,
            (tk, tk + dt),
            np.concatenate([x_curr, np.eye(6).reshape(-1)]),
            method="DOP853",
            rtol=1e-12,
            atol=1e-14,
        )
        x_curr = sol.y[:6, -1]
        Fk = sol.y[6:, -1].reshape(6, 6)
        step_jacs.append(Fk.tolist())
        phi_total = Fk @ phi_total

    epsilons = [1e-5, 3e-5, 1e-4, 3e-4]
    tiers = []
    for rtol, atol in ((1e-9, 1e-11), (1e-11, 1e-13)):
        x_nom = solve_ivp(
            lambda t, x: _rhs(t, x, scale), (t0, t_imp), x0, method="DOP853", rtol=rtol, atol=atol
        ).y[:, -1]
        rollouts = []
        for eps in epsilons:
            x_eps = solve_ivp(
                lambda t, x: _rhs(t, x, scale),
                (t0, t_imp),
                x0 + eps * dx0,
                method="DOP853",
                rtol=rtol,
                atol=atol,
            ).y[:, -1]
            rollouts.append({"eps": eps, "x_eps": x_eps.tolist(), "part4_bound": 5.0e3 * (eps**2)})
        tiers.append({"rtol": rtol, "atol": atol, "x_nom": x_nom.tolist(), "rollouts": rollouts})

    # Impact saltation fields derived from terminal state x_curr (zero hand-entered vectors in tests)
    f_minus = _rhs(t_imp, x_curr, scale)
    D_x_R = np.eye(6, dtype=np.float64)
    D_x_R[5, 5] = -0.78
    x_plus = D_x_R @ x_curr
    f_plus = _rhs(t_imp, x_plus, scale)
    n_guard = np.array([1.0, 1.0, 1.0, 0.0, 0.0, 0.0], dtype=np.float64)

    return {
        "schema_version": "upstreamdrift.tangent_bundle.v1",
        "source_issue": "UpstreamDrift#13789",
        "upstream_commit": COMMIT_SHA,
        "engine_name": engine_name,
        "engine_version": engine_version,
        "timestep_s": dt,
        "state_dim": 6,
        "state_order": STATE_ORDER,
        "operating_point": {
            "t_window_start_s": t0,
            "t_imp_s": t_imp,
            "x_window_start": x0.tolist(),
        },
        "step_jacobians": step_jacs,
        "phi_window": phi_total.tolist(),
        "delta_x0": dx0.tolist(),
        "scaling_tiers": tiers,
        "impact": {
            "D_x_R": D_x_R.tolist(),
            "f_minus": f_minus.tolist(),
            "f_plus": f_plus.tolist(),
            "n_guard": n_guard.tolist(),
            "dt_g": 0.0,
            "dt_R": [0.0] * 6,
        },
    }


def _write_suite(tmp_path: Path, **overrides: dict[str, object]) -> list[Path]:
    specs = [
        ("mujoco", "3.4.0", 1.000),
        ("pinocchio", "3.3.1", 1.004),
        ("drake", "1.39.0", 0.997),
    ]
    tmp_path.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for name, ver, sc in specs:
        payload = _build_bundle(name, ver, scale=sc)
        if name in overrides:
            payload.update(overrides[name])
        p = tmp_path / f"{name}_bundle.json"
        p.write_text(json.dumps(payload, sort_keys=True), encoding="utf-8")
        paths.append(p)
    return paths


def test_verified_suite_determinism_and_last_150ms_ftle(tmp_path: Path) -> None:
    paths = _write_suite(tmp_path)
    r1 = verify_5187_bundle_suite(paths)
    r2 = verify_5187_bundle_suite(paths)
    assert r1.canonical_sha256 == r2.canonical_sha256
    assert r1.window_duration_s == pytest.approx(0.150, abs=1e-12)
    for eng in ("mujoco", "pinocchio", "drake"):
        assert np.isfinite(r1.engines[eng].ftle_150ms_per_s)
        assert r1.engines[eng].phi_cocycle_err <= 1e-10


def test_two_tolerance_eps_squared_scaling_and_bad_slope_raises(tmp_path: Path) -> None:
    paths = _write_suite(tmp_path)
    rep = verify_5187_bundle_suite(paths)
    for eng in ("mujoco", "pinocchio", "drake"):
        assert len(rep.engines[eng].scaling_slopes) >= 2
        for slope, r2 in rep.engines[eng].scaling_slopes:
            assert abs(slope - 2.0) <= 0.2 and r2 >= 0.995

    bad = json.loads(paths[0].read_text(encoding="utf-8"))
    for tier in bad["scaling_tiers"]:
        x_nom = np.asarray(tier["x_nom"], dtype=np.float64)
        for r in tier["rollouts"]:
            r["x_eps"] = (x_nom + r["eps"] * 1e-2).tolist()  # O(eps^1) corrupt slope
    paths[0].write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(ScalingContractError):
        verify_5187_bundle_suite(paths)


def test_cross_engine_disagreement_and_timestep_mismatch_raises(tmp_path: Path) -> None:
    paths = _write_suite(tmp_path)
    rep = verify_5187_bundle_suite(paths)
    assert set(rep.pairwise_disagreement) == {
        ("mujoco", "pinocchio"),
        ("mujoco", "drake"),
        ("pinocchio", "drake"),
    }
    for metrics in rep.pairwise_disagreement.values():
        assert metrics.frobenius_norm > 0.0 and metrics.spectral_norm > 0.0

    bad_paths = _write_suite(tmp_path / "bad_dt", drake={"timestep_s": 0.002})
    with pytest.raises(TimestepMismatchError):
        verify_5187_bundle_suite(bad_paths)


def test_saltation_matrix_rank_nullspace_and_grazing_raises(tmp_path: Path) -> None:
    paths = _write_suite(tmp_path)
    rep = verify_5187_bundle_suite(paths)
    for eng in ("mujoco", "pinocchio", "drake"):
        salt = rep.engines[eng].saltation
        assert salt.jump_rank == 1
        assert salt.nullspace_max_err <= 1e-12
        assert abs(salt.transversality_denom) >= 1e-6

    bad = json.loads(paths[0].read_text(encoding="utf-8"))
    bad["impact"]["n_guard"] = [0.0] * 6  # grazing / zero transversality
    paths[0].write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(SaltationContractError):
        verify_5187_bundle_suite(paths)


@pytest.mark.parametrize("field,val", [("upstream_commit", "abc1234"), ("timestep_s", True)])
def test_provenance_lock_rejects_bad_commit_and_bool(
    tmp_path: Path, field: str, val: object
) -> None:
    paths = _write_suite(tmp_path, mujoco={field: val})
    with pytest.raises(BundleProvenanceError):
        verify_5187_bundle_suite(paths)


def test_numeric_fields_reject_strings_and_ragged_input(tmp_path: Path) -> None:
    """String-encoded numbers, non-numeric text and ragged arrays are contract errors."""
    paths = _write_suite(tmp_path)
    good = json.loads(paths[0].read_text(encoding="utf-8"))
    bad_values = (
        ["0.4", "-0.3", "0.5", "0.2", "-0.4", "0.5"],  # string-encoded floats
        ["x", "y", "z", "w", "v", "u"],  # non-numeric strings
        [[1.0, 2.0], [3.0]],  # ragged nested sequence
    )
    for bad in bad_values:
        paths[0].write_text(json.dumps(dict(good, delta_x0=bad)), encoding="utf-8")
        with pytest.raises(BundleProvenanceError):
            verify_5187_bundle_suite(paths)


def test_malformed_nested_containers_raise_contract_error(tmp_path: Path) -> None:
    """A non-mapping tier, non-list rollouts or non-mapping rollout is a contract error."""
    paths = _write_suite(tmp_path)
    good = json.loads(paths[0].read_text(encoding="utf-8"))
    tier = good["scaling_tiers"][0]
    bad_tiers = (
        [7],  # tier is not a mapping
        [dict(tier, rollouts=5)],  # rollouts is not a sequence
        [dict(tier, rollouts={"eps": 1e-5})],  # rollout is not a mapping
    )
    for bad in bad_tiers:
        paths[0].write_text(json.dumps(dict(good, scaling_tiers=bad)), encoding="utf-8")
        with pytest.raises(BundleProvenanceError):
            verify_5187_bundle_suite(paths)


@pytest.mark.parametrize("field", ["rtol", "atol"])
@pytest.mark.parametrize("bad", [0.0, -1e-9])
def test_tier_tolerances_must_be_positive(tmp_path: Path, field: str, bad: float) -> None:
    paths = _write_suite(tmp_path)
    good = json.loads(paths[0].read_text(encoding="utf-8"))
    tiers = [dict(t, **{field: bad}) for t in good["scaling_tiers"]]
    paths[0].write_text(json.dumps(dict(good, scaling_tiers=tiers)), encoding="utf-8")
    with pytest.raises(ScalingContractError):
        verify_5187_bundle_suite(paths)


def test_astronomical_integer_magnitude_is_a_contract_error(tmp_path: Path) -> None:
    """A JSON integer beyond float64 range must not escape as a raw OverflowError."""
    paths = _write_suite(tmp_path)
    good = json.loads(paths[0].read_text(encoding="utf-8"))
    huge = 10**400
    for field, bad in (
        ("delta_x0", [huge] + good["delta_x0"][1:]),
        ("timestep_s", huge),
    ):
        paths[0].write_text(json.dumps(dict(good, **{field: bad})), encoding="utf-8")
        with pytest.raises(BundleProvenanceError):
            verify_5187_bundle_suite(paths)


def test_each_tier_needs_three_distinct_eps(tmp_path: Path) -> None:
    """A 2-point tier fits R^2 == 1.0 vacuously, so each tier needs >= 3 distinct eps."""
    paths = _write_suite(tmp_path)
    good = json.loads(paths[0].read_text(encoding="utf-8"))
    tiers = [t for t in good["scaling_tiers"]]
    tiers[0] = dict(tiers[0], rollouts=tiers[0]["rollouts"][:2])
    paths[0].write_text(json.dumps(dict(good, scaling_tiers=tiers)), encoding="utf-8")
    with pytest.raises(ScalingContractError):
        verify_5187_bundle_suite(paths)


def test_ftle_window_must_be_the_operating_point_span(tmp_path: Path) -> None:
    """The 150 ms FTLE window must end at impact, not be any 150 ms of the swing."""
    paths = _write_suite(tmp_path)
    for path in paths:
        payload = json.loads(path.read_text(encoding="utf-8"))
        payload["operating_point"]["t_window_start_s"] = 0.0
        payload["operating_point"]["t_imp_s"] = 2.0
        path.write_text(json.dumps(payload, sort_keys=True), encoding="utf-8")
    with pytest.raises(BundleProvenanceError):
        verify_5187_bundle_suite(paths)


def test_near_grazing_impact_still_verifies(tmp_path: Path) -> None:
    """A denom just above the grazing floor must pass despite rounding residuals."""
    paths = _write_suite(tmp_path)
    for path in paths:
        payload = json.loads(path.read_text(encoding="utf-8"))
        impact = payload["impact"]
        n_guard = np.asarray(impact["n_guard"], dtype=np.float64)
        f_minus = np.asarray(impact["f_minus"], dtype=np.float64)
        impact["dt_g"] = 1e-4 - float(n_guard @ f_minus)
        path.write_text(json.dumps(payload, sort_keys=True), encoding="utf-8")
    rep = verify_5187_bundle_suite(paths)
    for eng in ("mujoco", "pinocchio", "drake"):
        assert abs(rep.engines[eng].saltation.transversality_denom) == pytest.approx(1e-4, rel=1e-9)


def test_duplicate_json_keys_are_rejected(tmp_path: Path) -> None:
    """A repeated JSON key must not silently let the last value win."""
    paths = _write_suite(tmp_path)
    text = paths[0].read_text(encoding="utf-8")
    duplicated = text.replace(
        '"engine_name": "mujoco"', '"engine_name": "drake", "engine_name": "mujoco"', 1
    )
    assert duplicated != text
    paths[0].write_text(duplicated, encoding="utf-8")
    with pytest.raises(BundleProvenanceError):
        verify_5187_bundle_suite(paths)


@pytest.mark.parametrize("bad", ["missing", "directory", "bare-string"])
def test_bundle_paths_fail_closed_on_os_errors_and_strings(tmp_path: Path, bad: str) -> None:
    """Missing paths, directories and a bare string are contract errors, not raw OSError."""
    paths = _write_suite(tmp_path)
    target: object
    if bad == "missing":
        target = [tmp_path / "absent_bundle.json"]
    elif bad == "directory":
        target = [tmp_path]
    else:
        target = str(paths[0])
    with pytest.raises(BundleProvenanceError):
        verify_5187_bundle_suite(target)  # type: ignore[arg-type]


@pytest.mark.parametrize("bad", ["oversized-int", "deep-nesting", "nul-in-path"])
def test_undecodable_bundles_fail_closed(tmp_path: Path, bad: str) -> None:
    """Decoder and path errors that are not JSONDecodeError/OSError still fail closed."""
    paths = _write_suite(tmp_path)
    target = tmp_path / "bad.json"
    if bad == "oversized-int":
        target.write_text('{"state_dim": 1' + "0" * 5000 + "}", encoding="utf-8")
    elif bad == "deep-nesting":
        target.write_text("[" * 100_000, encoding="utf-8")
    else:
        target = tmp_path / "bad\x00.json"
    with pytest.raises(BundleProvenanceError):
        verify_5187_bundle_suite([target, *paths[1:]])


@pytest.mark.parametrize("entry", [7, None, b"mujoco_bundle.json"])
def test_bundle_path_entries_must_be_str_or_path(tmp_path: Path, entry: object) -> None:
    paths = _write_suite(tmp_path)
    with pytest.raises(BundleProvenanceError, match="entries"):
        verify_5187_bundle_suite(cast(Any, [entry, *paths[1:]]))


@pytest.mark.parametrize(
    "overrides",
    [
        {"D_x_R": [[1e200] * 6] * 6, "f_minus": [1e200] * 6},
        {"n_guard": [1e308] * 6, "dt_g": 1e308},
        {"f_plus": [1e308] * 6, "dt_R": [-1e308] * 6},
    ],
)
def test_overflowing_impact_products_fail_closed(
    tmp_path: Path, overrides: dict[str, object]
) -> None:
    """Finite inputs whose products overflow must not reach the SVD as inf or NaN."""
    paths = _write_suite(tmp_path)
    good = json.loads(paths[0].read_text(encoding="utf-8"))
    good["impact"].update(overrides)
    paths[0].write_text(json.dumps(good), encoding="utf-8")
    # Overflow-to-inf raises the contract error on every build, but the NumPy RuntimeWarning is
    # BLAS-dependent (np.linalg.norm can return inf silently), so assert only the fail-closed
    # contract and keep the optional warning from leaking into the suite's warnings summary.
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        with pytest.raises(SaltationContractError, match="non-finite"):
            verify_5187_bundle_suite(paths)


@pytest.mark.parametrize(
    "field,suffix",
    [("upstream_commit", "\n"), ("engine_version", "\n")],
)
def test_provenance_locks_reject_a_trailing_newline(
    tmp_path: Path, field: str, suffix: str
) -> None:
    """``$`` also matches before a final newline; the locks must match the whole value."""
    paths = _write_suite(tmp_path)
    for path in paths:
        bundle = json.loads(path.read_text(encoding="utf-8"))
        bundle[field] = bundle[field] + suffix
        path.write_text(json.dumps(bundle), encoding="utf-8")
    with pytest.raises(BundleProvenanceError, match=field):
        verify_5187_bundle_suite(paths)


def _giant_phi_suite(tmp_path: Path, exponent: int, offsets: tuple[int, int, int]) -> list[Path]:
    """Rewrite each bundle as Phi = sign * 2**(exponent + offset) * I, keeping its tiers valid.

    Every factor is a power of two, so the composed product equals ``phi_window`` bit for bit and
    the cocycle residual stays zero. ``delta_x0`` carries the reciprocal factor, which leaves
    ``Phi_win @ delta_x0`` (the only place the verifier consumes it) unchanged.
    """
    paths = _write_suite(tmp_path)
    for index, path in enumerate(paths):
        bundle = json.loads(path.read_text(encoding="utf-8"))
        phi = np.asarray(bundle["phi_window"], dtype=np.float64)
        travel = phi @ np.asarray(bundle["delta_x0"], dtype=np.float64)
        power = exponent + offsets[index]
        sign = -1.0 if index == 1 else 1.0
        steps = len(bundle["step_jacobians"])
        base, extra = divmod(power, steps)
        factors = [2.0 ** (base + 1)] * extra + [2.0**base] * (steps - extra)
        factors[0] *= sign
        bundle["step_jacobians"] = [(f * np.eye(6)).tolist() for f in factors]
        bundle["phi_window"] = (sign * 2.0**power * np.eye(6)).tolist()
        bundle["delta_x0"] = ((sign * travel) / 2.0**power).tolist()
        path.write_text(json.dumps(bundle, sort_keys=True), encoding="utf-8")
    return paths


def test_cross_engine_disagreement_of_huge_finite_phi_stays_finite(tmp_path: Path) -> None:
    """||Phi_i - Phi_j||_F squares its entries, so a huge Phi must not report inf or NaN."""
    paths = _giant_phi_suite(tmp_path, 600, (0, 1, 2))
    report = verify_5187_bundle_suite(paths)
    for metrics in report.pairwise_disagreement.values():
        assert math.isfinite(metrics.frobenius_norm) and metrics.frobenius_norm > 0.0
        assert math.isfinite(metrics.spectral_norm) and metrics.spectral_norm > 0.0
        assert math.isfinite(metrics.rel_frobenius_norm) and metrics.rel_frobenius_norm > 0.0


def test_disagreement_beyond_float64_fails_closed(tmp_path: Path) -> None:
    """A difference that cannot be represented is a contract error, not a raw ValueError."""
    paths = _giant_phi_suite(tmp_path, 1023, (0, 0, -1))
    with pytest.raises(BundleProvenanceError, match="finite"):
        verify_5187_bundle_suite(paths)
