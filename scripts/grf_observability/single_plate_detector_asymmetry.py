"""Single-plate feasibility and lead-vs-trail detector asymmetry verifier (Claim 4)."""

from __future__ import annotations

import math
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import numpy as np
from numpy.typing import NDArray

PlateSide = Literal["lead", "trail"]

_GEOM_EPS = 1e-15
_TURN_TOL = 1e-6
_CLOSURE_TOL = 1e-12
_DEFAULT_REL_TOL = 1e-9
_DEFAULT_ABS_TOL = 1e-12


class SinglePlateContractError(ValueError):
    """Raised when a single-plate inversion or feasibility contract is violated."""


class SupportPolygonContractError(SinglePlateContractError):
    """Raised when a support polygon is degenerate, non-convex, or not CCW."""


class AsymmetryVerificationError(SinglePlateContractError):
    """Raised when a declared report disagrees with the recomputed verdict."""


def _require(
    cond: bool,
    message: str,
    exc_type: type[SinglePlateContractError] = SinglePlateContractError,
) -> None:
    if not cond:
        raise exc_type(message)


def _as_finite_f64(value: object, name: str) -> float:
    if isinstance(value, (bool, np.bool_, complex, np.complexfloating)):
        raise SinglePlateContractError(
            f"{name} must be a real finite scalar, got {type(value).__name__}"
        )
    if not isinstance(value, (int, float, np.integer, np.floating)):
        raise SinglePlateContractError(
            f"{name} must be a real finite scalar, got {type(value).__name__}"
        )
    try:
        out = float(value)
    except OverflowError as exc:
        raise SinglePlateContractError(f"{name} overflowed float64 conversion") from exc
    if not math.isfinite(out):
        raise SinglePlateContractError(f"{name} must be finite, got {value!r}")
    return out


def _as_pos_f64(value: object, name: str) -> float:
    out = _as_finite_f64(value, name)
    _require(out > 0.0, f"{name} must be > 0, got {out}")
    return out


def _as_nonneg_f64(value: object, name: str) -> float:
    out = _as_finite_f64(value, name)
    _require(out >= 0.0, f"{name} must be >= 0, got {out}")
    return out


def _as_int(value: object, name: str) -> int:
    if isinstance(value, (bool, np.bool_)) or not isinstance(value, (int, np.integer)):
        raise SinglePlateContractError(f"{name} must be an integer, got {type(value).__name__}")
    return int(value)


def _require_plate_side(value: object) -> None:
    _require(
        type(value) is str and value in ("lead", "trail"),
        f"plate_under must be 'lead' or 'trail', got {value!r}",
    )


def _as_bool(value: object, name: str) -> bool:
    _require(isinstance(value, (bool, np.bool_)), f"{name} must be a bool, got {value!r}")
    return bool(value)


def _as_rel_tol(value: object, name: str = "rel_tol") -> float:
    out = _as_finite_f64(value, name)
    _require(0.0 <= out < 1.0, f"{name} must satisfy 0 <= {name} < 1, got {out}")
    return out


def _close(declared: float, recomputed: float, rel_tol: float, abs_tol: float) -> bool:
    return math.isclose(declared, recomputed, rel_tol=rel_tol, abs_tol=abs_tol)


def _as_f64_array(
    value: object,
    shape: tuple[int, ...],
    name: str,
    *,
    allow_any_rows: bool = False,
) -> NDArray[np.float64]:
    # Preserve scalar types in mixed sequences until the contract has rejected
    # booleans. An inferred numeric dtype would silently turn False into 0.
    try:
        arr = (
            np.asarray(value) if isinstance(value, np.ndarray) else np.asarray(value, dtype=object)
        )
    except (TypeError, ValueError, OverflowError, RecursionError) as exc:
        raise SinglePlateContractError(f"{name} must be a rectangular numeric array") from exc
    # Check rank before iterating. NumPy can represent a recursive list as an
    # object array with more dimensions than its flat iterator supports.
    if allow_any_rows:
        _require(
            arr.ndim == 2 and arr.shape[1] == shape[1],
            f"{name} must have shape (K, {shape[1]}), got {arr.shape}",
        )
    else:
        _require(arr.shape == shape, f"{name} must have shape {shape}, got {arr.shape}")
    if np.issubdtype(arr.dtype, np.bool_) or np.issubdtype(arr.dtype, np.complexfloating):
        raise SinglePlateContractError(f"{name} must not have bool or complex dtype ({arr.dtype})")
    out: NDArray[np.float64]
    if arr.dtype == object:
        flat = [_as_finite_f64(el, f"{name}[]") for el in arr.flat]
        out = np.array(flat, dtype=np.float64).reshape(arr.shape)
    else:
        if not np.issubdtype(arr.dtype, np.number):
            raise SinglePlateContractError(f"{name} must have numeric dtype, got {arr.dtype}")
        out = np.array(arr, dtype=np.float64, copy=True)
    _require(bool(np.all(np.isfinite(out))), f"{name} must contain only finite values")
    return out


def _as_f64_vec(value: object, length: int, name: str) -> NDArray[np.float64]:
    return _as_f64_array(value, (length,), name)


def _freeze(arr: NDArray[np.float64]) -> NDArray[np.float64]:
    out = np.array(arr, dtype=np.float64, copy=True)
    out.setflags(write=False)
    return out


def _validate_ccw_convex_hull(hull: object, name: str = "hull_xy_m") -> NDArray[np.float64]:
    pts = _as_f64_array(hull, (-1, 2), name, allow_any_rows=True)
    n_pts = pts.shape[0]
    _require(
        n_pts >= 3,
        f"{name} must have at least 3 vertices, got {n_pts}",
        SupportPolygonContractError,
    )

    edges = np.roll(pts, -1, axis=0) - pts
    edge_lengths = np.hypot(edges[:, 0], edges[:, 1])
    _require(
        bool(np.all(edge_lengths > _GEOM_EPS)),
        f"{name} has zero-length edge",
        SupportPolygonContractError,
    )

    next_edges = np.roll(edges, -1, axis=0)
    crosses = edges[:, 0] * next_edges[:, 1] - edges[:, 1] * next_edges[:, 0]
    _require(
        bool(np.all(crosses > _GEOM_EPS)),
        f"{name} must be strictly convex and counter-clockwise",
        SupportPolygonContractError,
    )
    # Left turns alone also describe a pentagram; a simple hull makes exactly one revolution.
    dots = np.sum(edges * next_edges, axis=1)
    turns = float(np.sum(np.arctan2(crosses, dots))) / (2.0 * math.pi)
    _require(
        abs(turns - 1.0) <= _TURN_TOL,
        f"{name} winds around itself {turns:.3g} times; it must be simple (one turn)",
        SupportPolygonContractError,
    )

    next_pts = np.roll(pts, -1, axis=0)
    signed_area = 0.5 * float(np.sum(pts[:, 0] * next_pts[:, 1] - next_pts[:, 0] * pts[:, 1]))
    _require(
        signed_area > _GEOM_EPS,
        f"{name} must have positive signed area, got {signed_area}",
        SupportPolygonContractError,
    )
    return pts


def _skew(vec: NDArray[np.float64]) -> NDArray[np.float64]:
    x, y, z = float(vec[0]), float(vec[1]), float(vec[2])
    return np.array(
        [[0.0, -z, y], [z, 0.0, -x], [-y, x, 0.0]],
        dtype=np.float64,
    )


def _grasp_matrix(p_from: NDArray[np.float64], p_to: NDArray[np.float64]) -> NDArray[np.float64]:
    g_mat = np.eye(6, dtype=np.float64)
    g_mat[3:6, 0:3] = _skew(p_from - p_to)
    return g_mat


def _shift_wrench(
    w: NDArray[np.float64], p_from: NDArray[np.float64], p_to: NDArray[np.float64]
) -> NDArray[np.float64]:
    force = w[0:3]
    moment = w[3:6] + np.cross(p_from - p_to, force)
    return np.array(
        [force[0], force[1], force[2], moment[0], moment[1], moment[2]],
        dtype=np.float64,
    )


@dataclass(frozen=True)
class BilateralStanceState:
    """Bilateral stance geometry, true foot wrenches, and support polygons."""

    p_base_m: NDArray[np.float64]
    p_lead_m: NDArray[np.float64]
    p_trail_m: NDArray[np.float64]
    w_lead_true: NDArray[np.float64]
    w_trail_true: NDArray[np.float64]
    hull_lead_m: NDArray[np.float64]
    hull_trail_m: NDArray[np.float64]
    mu_friction: float

    def __post_init__(self) -> None:
        object.__setattr__(self, "p_base_m", _freeze(_as_f64_vec(self.p_base_m, 3, "p_base_m")))
        object.__setattr__(self, "p_lead_m", _freeze(_as_f64_vec(self.p_lead_m, 3, "p_lead_m")))
        object.__setattr__(self, "p_trail_m", _freeze(_as_f64_vec(self.p_trail_m, 3, "p_trail_m")))
        object.__setattr__(
            self, "w_lead_true", _freeze(_as_f64_vec(self.w_lead_true, 6, "w_lead_true"))
        )
        object.__setattr__(
            self, "w_trail_true", _freeze(_as_f64_vec(self.w_trail_true, 6, "w_trail_true"))
        )
        object.__setattr__(
            self,
            "hull_lead_m",
            _freeze(_validate_ccw_convex_hull(self.hull_lead_m, "hull_lead_m")),
        )
        object.__setattr__(
            self,
            "hull_trail_m",
            _freeze(_validate_ccw_convex_hull(self.hull_trail_m, "hull_trail_m")),
        )
        object.__setattr__(self, "mu_friction", _as_pos_f64(self.mu_friction, "mu_friction"))


@dataclass(frozen=True)
class SinglePlateInversionReport:
    """Exact 6-DOF single-plate wrench inversion report."""

    plate_under: PlateSide
    linear_overdetermination_eqs: int
    closure_residual_norm: float
    w_inferred_unmeasured: NDArray[np.float64]

    def __post_init__(self) -> None:
        _require_plate_side(self.plate_under)
        overdet = _as_int(self.linear_overdetermination_eqs, "linear_overdetermination_eqs")
        object.__setattr__(self, "linear_overdetermination_eqs", overdet)
        _require(overdet == 0, "linear_overdetermination_eqs must be 0 for a single plate")
        closure = _as_finite_f64(self.closure_residual_norm, "closure_residual_norm")
        object.__setattr__(self, "closure_residual_norm", closure)
        _require(closure >= 0.0, f"closure_residual_norm must be >= 0, got {closure}")
        _require(
            closure <= _CLOSURE_TOL,
            f"closure_residual_norm must be <= {_CLOSURE_TOL}, got {closure}",
        )
        object.__setattr__(
            self,
            "w_inferred_unmeasured",
            _freeze(_as_f64_vec(self.w_inferred_unmeasured, 6, "w_inferred_unmeasured")),
        )


@dataclass(frozen=True)
class FeasibilityReport:
    """One-sided physical feasibility checks for a single foot wrench."""

    fz_nonnegative: bool
    friction_cone: bool
    cop_inside: bool
    detected: bool
    fz_margin_N: float
    friction_margin_N: float
    cop_xy_m: tuple[float, float] | None
    cop_margin_m: float | None

    def __post_init__(self) -> None:
        flags: dict[str, bool] = {}
        for field in ("fz_nonnegative", "friction_cone", "cop_inside", "detected"):
            flags[field] = _as_bool(getattr(self, field), field)
            object.__setattr__(self, field, flags[field])
        for field in ("fz_margin_N", "friction_margin_N"):
            object.__setattr__(self, field, _as_finite_f64(getattr(self, field), field))
        _require(
            not flags["friction_cone"] or flags["fz_nonnegative"],
            "friction_cone requires fz_nonnegative",
        )
        _require(
            flags["detected"]
            == (not (flags["fz_nonnegative"] and flags["friction_cone"] and flags["cop_inside"])),
            "detected must equal not (fz_nonnegative and friction_cone and cop_inside)",
        )
        both_none = self.cop_xy_m is None and self.cop_margin_m is None
        both_set = self.cop_xy_m is not None and self.cop_margin_m is not None
        _require(both_none or both_set, "cop_xy_m and cop_margin_m must be both None or both set")
        if both_none:
            _require(not flags["cop_inside"], "cop_inside requires cop_xy_m and cop_margin_m")
        if both_set and self.cop_xy_m is not None:
            _require(
                isinstance(self.cop_xy_m, tuple) and len(self.cop_xy_m) == 2,
                "cop_xy_m must be a tuple of length 2",
            )
            cop_xy: tuple[float, float] = self.cop_xy_m
            cop = tuple(_as_finite_f64(v, "cop_xy_m[]") for v in cop_xy)
            object.__setattr__(self, "cop_xy_m", cop)
            object.__setattr__(
                self, "cop_margin_m", _as_finite_f64(self.cop_margin_m, "cop_margin_m")
            )


@dataclass(frozen=True)
class DetectorAsymmetryReport:
    """Batch comparison of lead-plate vs trail-plate detector sensitivity."""

    n_cases: int
    lead_plate_detected: int
    trail_plate_detected: int
    asymmetry_delta: int
    lead_cases: tuple[FeasibilityReport, ...]
    trail_cases: tuple[FeasibilityReport, ...]

    def __post_init__(self) -> None:
        for field in ("n_cases", "lead_plate_detected", "trail_plate_detected", "asymmetry_delta"):
            object.__setattr__(self, field, _as_int(getattr(self, field), field))
        _require(self.n_cases >= 0, f"n_cases must be >= 0, got {self.n_cases}")
        for field in ("lead_cases", "trail_cases"):
            cases = getattr(self, field)
            _require(
                isinstance(cases, tuple) and all(isinstance(c, FeasibilityReport) for c in cases),
                f"{field} must be a tuple of FeasibilityReport",
            )
            _require(len(cases) == self.n_cases, f"{field} length must equal n_cases")
        lead_count = sum(1 for c in self.lead_cases if c.detected)
        trail_count = sum(1 for c in self.trail_cases if c.detected)
        _require(
            self.lead_plate_detected == lead_count, "lead_plate_detected must count lead_cases"
        )
        _require(
            self.trail_plate_detected == trail_count, "trail_plate_detected must count trail_cases"
        )
        _require(
            self.asymmetry_delta == self.lead_plate_detected - self.trail_plate_detected,
            "asymmetry_delta must equal lead_plate_detected - trail_plate_detected",
        )


def invert_single_plate_wrench(
    state: BilateralStanceState,
    *,
    plate_under: PlateSide,
    residual_base: NDArray[np.float64] | None = None,
) -> SinglePlateInversionReport:
    """Invert the unmeasured foot wrench from single-plate stance and base residual."""
    _require(isinstance(state, BilateralStanceState), "state must be a BilateralStanceState")
    _require_plate_side(plate_under)

    delta = (
        np.zeros(6, dtype=np.float64)
        if residual_base is None
        else _as_f64_vec(residual_base, 6, "residual_base")
    )

    p_base = _as_f64_vec(state.p_base_m, 3, "p_base_m")
    p_lead = _as_f64_vec(state.p_lead_m, 3, "p_lead_m")
    p_trail = _as_f64_vec(state.p_trail_m, 3, "p_trail_m")
    w_lead = _as_f64_vec(state.w_lead_true, 6, "w_lead_true")
    w_trail = _as_f64_vec(state.w_trail_true, 6, "w_trail_true")

    w_total = (
        _shift_wrench(w_lead, p_lead, p_base) + _shift_wrench(w_trail, p_trail, p_base) + delta
    )

    if plate_under == "lead":
        p_m, w_m, p_u = p_lead, w_lead, p_trail
    else:
        p_m, w_m, p_u = p_trail, w_trail, p_lead

    g_u = _grasp_matrix(p_u, p_base)
    rank_u = int(np.linalg.matrix_rank(g_u))
    _require(rank_u == 6, f"G_u must have rank 6, got {rank_u}")

    w_m_base = _shift_wrench(w_m, p_m, p_base)
    w_u_inferred = _shift_wrench(w_total - w_m_base, p_base, p_u)
    closure_norm = float(
        np.linalg.norm((w_m_base + _shift_wrench(w_u_inferred, p_u, p_base)) - w_total)
    )
    _require(
        closure_norm <= _CLOSURE_TOL,
        f"closure_residual_norm exceeded {_CLOSURE_TOL}: {closure_norm}",
    )

    return SinglePlateInversionReport(
        plate_under=plate_under,
        linear_overdetermination_eqs=0,
        closure_residual_norm=closure_norm,
        w_inferred_unmeasured=_freeze(w_u_inferred),
    )


def evaluate_physical_feasibility(
    wrench_local: NDArray[np.float64],
    hull_xy_m: NDArray[np.float64],
    *,
    mu_friction: float,
    fz_min_N: float = 1e-9,
    tol: float = 1e-12,
) -> FeasibilityReport:
    """Evaluate unilateral normal force, Coulomb friction cone, and CoP hull containment."""
    w = _as_f64_vec(wrench_local, 6, "wrench_local")
    pts = _validate_ccw_convex_hull(hull_xy_m, "hull_xy_m")
    mu = _as_pos_f64(mu_friction, "mu_friction")
    fz_min = _as_pos_f64(fz_min_N, "fz_min_N")
    tol_f = _as_nonneg_f64(tol, "tol")

    fx, fy, fz, mx, my, _ = (float(w[i]) for i in range(6))
    fz_nonnegative = fz >= 0.0
    fz_margin = fz

    f_xy_norm = float(math.hypot(fx, fy))
    friction_margin = mu * fz - f_xy_norm
    friction_cone = fz >= 0.0 and f_xy_norm <= mu * fz + tol_f

    if fz <= fz_min:
        cop_xy_m: tuple[float, float] | None = None
        cop_margin_m: float | None = None
        cop_inside = False
    else:
        cop_x = -my / fz
        cop_y = mx / fz
        cop_xy_m = (cop_x, cop_y)
        edges = np.roll(pts, -1, axis=0) - pts
        lengths = np.hypot(edges[:, 0], edges[:, 1])
        rel_x = cop_x - pts[:, 0]
        rel_y = cop_y - pts[:, 1]
        signed_dists = (edges[:, 0] * rel_y - edges[:, 1] * rel_x) / lengths
        cop_margin_m = float(np.min(signed_dists))
        cop_inside = cop_margin_m >= -tol_f

    detected = not (fz_nonnegative and friction_cone and cop_inside)
    return FeasibilityReport(
        fz_nonnegative=fz_nonnegative,
        friction_cone=friction_cone,
        cop_inside=cop_inside,
        detected=detected,
        fz_margin_N=fz_margin,
        friction_margin_N=friction_margin,
        cop_xy_m=cop_xy_m,
        cop_margin_m=cop_margin_m,
    )


def evaluate_lead_vs_trail_asymmetry(
    state: BilateralStanceState,
    residuals_base: Sequence[NDArray[np.float64]],
    *,
    fz_min_N: float = 1e-9,
    tol: float = 1e-12,
) -> DetectorAsymmetryReport:
    """Compare single-plate detector sensitivity across lead vs. trail plate placement."""
    _require(isinstance(state, BilateralStanceState), "state must be a BilateralStanceState")
    _require(isinstance(residuals_base, Sequence), "residuals_base must be a sequence")
    fz_min = _as_pos_f64(fz_min_N, "fz_min_N")
    tol_f = _as_nonneg_f64(tol, "tol")

    lead_cases: list[FeasibilityReport] = []
    trail_cases: list[FeasibilityReport] = []

    for idx, raw_res in enumerate(residuals_base):
        res = _as_f64_vec(raw_res, 6, f"residuals_base[{idx}]")
        inv_lead = invert_single_plate_wrench(state, plate_under="lead", residual_base=res)
        lead_cases.append(
            evaluate_physical_feasibility(
                inv_lead.w_inferred_unmeasured,
                state.hull_trail_m,
                mu_friction=state.mu_friction,
                fz_min_N=fz_min,
                tol=tol_f,
            )
        )
        inv_trail = invert_single_plate_wrench(state, plate_under="trail", residual_base=res)
        trail_cases.append(
            evaluate_physical_feasibility(
                inv_trail.w_inferred_unmeasured,
                state.hull_lead_m,
                mu_friction=state.mu_friction,
                fz_min_N=fz_min,
                tol=tol_f,
            )
        )

    lead_detected = sum(1 for c in lead_cases if c.detected)
    trail_detected = sum(1 for c in trail_cases if c.detected)
    return DetectorAsymmetryReport(
        n_cases=len(lead_cases),
        lead_plate_detected=lead_detected,
        trail_plate_detected=trail_detected,
        asymmetry_delta=lead_detected - trail_detected,
        lead_cases=tuple(lead_cases),
        trail_cases=tuple(trail_cases),
    )


def _as_verified_f64(value: object, name: str) -> float:
    try:
        return _as_finite_f64(value, name)
    except SinglePlateContractError as exc:
        raise AsymmetryVerificationError(str(exc)) from exc


def _as_verified_f64_vec(value: object, length: int, name: str) -> NDArray[np.float64]:
    try:
        return _as_f64_vec(value, length, name)
    except (SinglePlateContractError, OverflowError, TypeError, ValueError) as exc:
        raise AsymmetryVerificationError(str(exc)) from exc


def _compare_feasibility(
    declared: FeasibilityReport,
    recomputed: FeasibilityReport,
    rel_tol: float,
    abs_tol: float,
    label: str,
) -> None:
    for field in ("fz_nonnegative", "friction_cone", "cop_inside", "detected"):
        _require(
            getattr(declared, field) is getattr(recomputed, field),
            f"{label}.{field} forged: expected the recomputed boolean",
            AsymmetryVerificationError,
        )
    for field in ("fz_margin_N", "friction_margin_N"):
        got_f = _as_verified_f64(getattr(declared, field), f"{label}.{field}")
        _require(
            _close(got_f, float(getattr(recomputed, field)), rel_tol, abs_tol),
            f"{label}.{field} forged: declared {getattr(declared, field)!r} "
            f"!= recomputed {getattr(recomputed, field)!r}",
            AsymmetryVerificationError,
        )
    for field in ("cop_xy_m", "cop_margin_m"):
        _require(
            (getattr(declared, field) is None) == (getattr(recomputed, field) is None),
            f"{label}.{field} presence forged",
            AsymmetryVerificationError,
        )
    if recomputed.cop_xy_m is not None and declared.cop_xy_m is not None:
        _require(
            type(declared.cop_xy_m) is tuple and len(declared.cop_xy_m) == 2,
            f"{label}.cop_xy_m forged: expected 2-tuple, got {declared.cop_xy_m!r}",
            AsymmetryVerificationError,
        )
        for axis, got, want in zip("xy", declared.cop_xy_m, recomputed.cop_xy_m, strict=True):
            got_f = _as_verified_f64(got, f"{label}.cop_{axis}_m")
            _require(
                _close(got_f, float(want), rel_tol, abs_tol),
                f"{label}.cop_{axis}_m forged: declared {got!r} != recomputed {want!r}",
                AsymmetryVerificationError,
            )
    if recomputed.cop_margin_m is not None:
        margin_f = _as_verified_f64(declared.cop_margin_m, f"{label}.cop_margin_m")
        _require(
            _close(margin_f, recomputed.cop_margin_m, rel_tol, abs_tol),
            f"{label}.cop_margin_m forged",
            AsymmetryVerificationError,
        )


def verify_feasibility_report(
    wrench_local: NDArray[np.float64],
    hull_xy_m: NDArray[np.float64],
    declared: FeasibilityReport,
    *,
    mu_friction: float,
    fz_min_N: float = 1e-9,
    tol: float = 1e-12,
    rel_tol: float = _DEFAULT_REL_TOL,
    abs_tol: float = _DEFAULT_ABS_TOL,
) -> FeasibilityReport:
    """Recompute one feasibility verdict and reject a forged declared record.

    Floats agree within ``rel_tol``/``abs_tol`` (relative to the recomputed
    magnitude, so the check scales with load); booleans and CoP presence
    must match exactly. Returns the recomputed report; inputs unmutated.
    """
    _require(isinstance(declared, FeasibilityReport), "declared must be a FeasibilityReport")
    rel = _as_rel_tol(rel_tol)
    abs_t = _as_nonneg_f64(abs_tol, "abs_tol")
    recomputed = evaluate_physical_feasibility(
        wrench_local, hull_xy_m, mu_friction=mu_friction, fz_min_N=fz_min_N, tol=tol
    )
    _compare_feasibility(declared, recomputed, rel, abs_t, "feasibility")
    return recomputed


def verify_single_plate_inversion(
    state: BilateralStanceState,
    declared: SinglePlateInversionReport,
    residual_base: NDArray[np.float64] | None = None,
    *,
    rel_tol: float = _DEFAULT_REL_TOL,
    abs_tol: float = _DEFAULT_ABS_TOL,
) -> SinglePlateInversionReport:
    """Recompute a single-plate inversion and reject a forged declared record."""
    _require(isinstance(state, BilateralStanceState), "state must be a BilateralStanceState")
    _require(
        isinstance(declared, SinglePlateInversionReport),
        "declared must be a SinglePlateInversionReport",
    )
    rel = _as_rel_tol(rel_tol)
    abs_t = _as_nonneg_f64(abs_tol, "abs_tol")
    recomputed = invert_single_plate_wrench(
        state, plate_under=declared.plate_under, residual_base=residual_base
    )
    _require(
        type(declared.linear_overdetermination_eqs) is int,
        "linear_overdetermination_eqs forged: expected int",
        AsymmetryVerificationError,
    )
    closure_f = _as_verified_f64(declared.closure_residual_norm, "declared.closure_residual_norm")
    w_declared = _as_verified_f64_vec(
        declared.w_inferred_unmeasured, 6, "declared.w_inferred_unmeasured"
    )
    _require(
        declared.linear_overdetermination_eqs == recomputed.linear_overdetermination_eqs,
        "linear_overdetermination_eqs forged",
        AsymmetryVerificationError,
    )
    _require(
        _close(closure_f, recomputed.closure_residual_norm, rel, abs_t),
        "closure_residual_norm forged",
        AsymmetryVerificationError,
    )
    _require(
        bool(
            np.allclose(
                w_declared,
                recomputed.w_inferred_unmeasured,
                rtol=rel,
                atol=abs_t,
            )
        ),
        "w_inferred_unmeasured forged: declared record disagrees with recomputation",
        AsymmetryVerificationError,
    )
    return recomputed


def verify_detector_asymmetry(
    state: BilateralStanceState,
    residuals_base: Sequence[NDArray[np.float64]],
    declared: DetectorAsymmetryReport,
    *,
    fz_min_N: float = 1e-9,
    tol: float = 1e-12,
    rel_tol: float = _DEFAULT_REL_TOL,
    abs_tol: float = _DEFAULT_ABS_TOL,
) -> DetectorAsymmetryReport:
    """Recompute the lead-vs-trail asymmetry verdict and reject forged records.

    Every count and per-case feasibility flag/margin/CoP in ``declared``
    must match a fresh ``evaluate_lead_vs_trail_asymmetry`` recomputation
    (floats within relative tolerances). Returns the recomputed report.
    """
    _require(isinstance(state, BilateralStanceState), "state must be a BilateralStanceState")
    _require(
        isinstance(declared, DetectorAsymmetryReport),
        "declared must be a DetectorAsymmetryReport",
    )
    rel = _as_rel_tol(rel_tol)
    abs_t = _as_nonneg_f64(abs_tol, "abs_tol")
    recomputed = evaluate_lead_vs_trail_asymmetry(state, residuals_base, fz_min_N=fz_min_N, tol=tol)
    for count_field in (
        "n_cases",
        "lead_plate_detected",
        "trail_plate_detected",
        "asymmetry_delta",
    ):
        _require(
            type(getattr(declared, count_field)) is int,
            f"{count_field} forged: expected int",
            AsymmetryVerificationError,
        )
    for side, cases in (
        ("lead", declared.lead_cases),
        ("trail", declared.trail_cases),
    ):
        _require(
            type(cases) is tuple,
            f"{side}_cases forged: expected tuple",
            AsymmetryVerificationError,
        )
        _require(
            len(cases) == recomputed.n_cases,
            f"{side}_cases forged: expected {recomputed.n_cases} cases, got {len(cases)}",
            AsymmetryVerificationError,
        )
        _require(
            all(isinstance(case, FeasibilityReport) for case in cases),
            f"{side}_cases forged: every case must be a FeasibilityReport",
            AsymmetryVerificationError,
        )
    _require(
        declared.n_cases == recomputed.n_cases
        and declared.lead_plate_detected == recomputed.lead_plate_detected
        and declared.trail_plate_detected == recomputed.trail_plate_detected
        and declared.asymmetry_delta == recomputed.asymmetry_delta,
        "declared asymmetry counts forged: "
        f"{(declared.n_cases, declared.lead_plate_detected, declared.trail_plate_detected, declared.asymmetry_delta)} "
        f"!= recomputed {(recomputed.n_cases, recomputed.lead_plate_detected, recomputed.trail_plate_detected, recomputed.asymmetry_delta)}",
        AsymmetryVerificationError,
    )
    for side, declared_cases, recomputed_cases in (
        ("lead", declared.lead_cases, recomputed.lead_cases),
        ("trail", declared.trail_cases, recomputed.trail_cases),
    ):
        for idx, (got, want) in enumerate(zip(declared_cases, recomputed_cases, strict=True)):
            _compare_feasibility(got, want, rel, abs_t, f"{side}_cases[{idx}]")
    return recomputed
