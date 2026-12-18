"""Gravity sign/SI-unit audit (#5911), z_up_rh plant; raise-guards survive python -O."""

import math
import re
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, make_dataclass, replace
from typing import Any, Final, cast

import numpy as np
from numpy.typing import NDArray

Float64Array = NDArray[np.float64]
CANONICAL_G0_MPS2: Final[float] = 9.80665
_EPS_MACH: Final[float] = float(np.finfo(np.float64).eps)
_MAX_VERIFIER_TOL: Final[float] = 1e-9
_MAX_COND_M: Final[float] = 1e6  # ceiling: _rel_tol <= 1e-5 * scale; worse M is rejected
_REPORT_SCALARS: Final[tuple[str, ...]] = ("g0_mps2", "v_grav_J", "v_grav_dot_W", "p_grav_W")
_REPORT_RESIDUALS: Final[tuple[str, ...]] = (
    "grad_fd_residual_Nm",
    "power_duality_residual_W",
    "grav_branch_residual_inf",
    "closure_residual_inf",
)
_NUM_ERRS = (OverflowError, ZeroDivisionError, FloatingPointError, np.linalg.LinAlgError)
CANONICAL_OPERATOR_SIGNATURES: Final[dict[str, str]] = dict(
    ztcf="ztcf/1", zvcf="zvcf/2", zvbl="zvbl/1", zvcp="zvcp/1"
)
_SI_KEYS = ("g0_mps2", "gravity_vec_mps2", "V_grav_J", "g_torque_Nm", "a_grav_rad_s2", "p_grav_W")
_SI_VALS = ("m/s^2", "m/s^2", "J", "N*m", "rad/s^2", "W")
CANONICAL_SI_UNITS: Final[dict[str, str]] = dict(zip(_SI_KEYS, _SI_VALS, strict=True))
_LEGACY_ALIAS: Final = re.compile(r"legacy\s+alias|legacy\s+`?zvcf/1", re.IGNORECASE)
_NEG_G0: Final = re.compile(r"g_0\s*=\s*-\s*\d")
_POS_G0: Final = re.compile(r"g_0\s*=\s*\+?" + re.escape(repr(CANONICAL_G0_MPS2)) + r"(?!\d)")


class GravityNotationAuditError(ValueError):
    """Base error for gravity-notation audit contract failures."""


_Base = GravityNotationAuditError
GravitySignViolationError = type("GravitySignViolationError", (_Base,), {})
GravityUnitViolationError = type("GravityUnitViolationError", (_Base,), {})
NotationContractViolationError = type("NotationContractViolationError", (_Base,), {})
_SE, _UE, _NE = GravitySignViolationError, GravityUnitViolationError, NotationContractViolationError
_Err = type[GravityNotationAuditError]


def _req(cond: bool, msg: str, exc: _Err = GravityNotationAuditError) -> None:
    """Raise *exc* with *msg* when *cond* is false (survives ``python -O``)."""
    if not cond:
        raise exc(msg)


@contextmanager
def _guard_numeric(msg: str) -> Iterator[None]:
    """Trap numeric overflow/underflow/singular errors as GravityNotationAuditError."""
    try:
        with np.errstate(over="raise", invalid="raise", divide="raise"):
            yield
    except GravityNotationAuditError:
        raise
    except _NUM_ERRS as exc:
        raise GravityNotationAuditError(msg) from exc


def _has_forbidden_element(seq: list[object] | tuple[object, ...]) -> bool:
    """Return True if *seq* contains any bool or complex element (recursively)."""
    for item in seq:
        if isinstance(item, (bool, np.bool_, complex, np.complexfloating)):
            return True
        if isinstance(item, np.ndarray) and item.dtype.kind in "bc":
            return True
        if isinstance(item, (list, tuple)) and _has_forbidden_element(item):
            return True
    return False


def _num(value: object, name: str, size: int = 0, positive: bool = False) -> float | Float64Array:
    """Coerce a real scalar/vector input to read-only float64, failing closed."""
    _req(not isinstance(value, (bool, np.bool_, complex, np.complexfloating)), f"{name} bad type")
    if size:
        _req(not isinstance(value, (str, bytes)), f"{name} must be a real numeric array")
        if isinstance(value, (list, tuple)):
            _req(not _has_forbidden_element(value), f"{name} bad element type")
        try:
            raw = np.asarray(value)
            _req(raw.dtype.kind in "fiu", f"{name} must be a real numeric array")
            out = np.array(raw, dtype=np.float64, copy=True)
        except GravityNotationAuditError:
            raise
        except (OverflowError, ValueError, TypeError) as exc:
            raise GravityNotationAuditError(f"{name} bad vector") from exc
        _req(out.shape == (size,) and bool(np.all(np.isfinite(out))), f"{name} bad vector")
        out.setflags(write=False)
        return out
    if not isinstance(value, (int, float, np.integer, np.floating)):
        raise GravityNotationAuditError(f"{name} must be real scalar")
    try:
        scalar = float(value)
    except (OverflowError, ValueError, TypeError) as exc:
        raise GravityNotationAuditError(f"{name} bad scalar") from exc
    _req(math.isfinite(scalar) and (scalar > 0.0 or not positive), f"{name} bad scalar")
    return scalar


def _cz(value: Any) -> Any:
    """Canonicalize -0.0 to +0.0, returning read-only arrays unchanged in shape."""
    if isinstance(value, np.ndarray):
        out = np.where(value == 0.0, 0.0, value).astype(np.float64, copy=True)
        out.setflags(write=False)
        return out
    return 0.0 if value == 0.0 else float(value)


def _inf(values: Float64Array) -> float:
    """Infinity norm of *values*, canonicalizing -0.0 to +0.0."""
    return _cz(float(np.linalg.norm(values, ord=np.inf))) if values.size else 0.0


@dataclass(frozen=True, eq=False)
class GravityAuditPlant:
    """Frozen double-pendulum plant with the z_up_rh gravity convention."""

    coordinate_frame: str
    m1_kg: float
    l1_m: float
    m2_kg: float
    l2_m: float
    g0_mps2: float
    gravity_vec_mps2: Float64Array

    def __post_init__(self) -> None:
        """Validate and canonicalize plant fields, failing closed."""
        _req(isinstance(self.coordinate_frame, str), "coordinate_frame must be str")
        for name in ("m1_kg", "l1_m", "m2_kg", "l2_m"):
            object.__setattr__(self, name, _num(getattr(self, name), name, positive=True))
        g0 = cast(float, _num(self.g0_mps2, "g0_mps2"))
        _req(g0 >= 0.0, "g0_mps2 must be >= 0", _SE)
        object.__setattr__(self, "g0_mps2", _cz(g0))
        vec = cast(Float64Array, _num(self.gravity_vec_mps2, "gravity_vec_mps2", 3))
        _req(
            bool(np.allclose(vec, [0.0, 0.0, -g0], rtol=1e-12, atol=1e-14)),
            "bad gravity_vec",
            _SE,
        )
        _req(self.coordinate_frame == "z_up_rh", "frame must be 'z_up_rh'", _SE)
        object.__setattr__(self, "gravity_vec_mps2", _cz(vec))


@dataclass(frozen=True, eq=False)
class GravityAuditState:
    """Frozen (q, v, u) state with per-field float64 vector validation."""

    q_rad: Float64Array
    v_rad_s: Float64Array
    u_nm: Float64Array

    def __post_init__(self) -> None:
        """Validate and canonicalize state fields, failing closed."""
        for name in ("q_rad", "v_rad_s", "u_nm"):
            object.__setattr__(self, name, _num(getattr(self, name), name, 2))


def _report(name: str, fields: str) -> Any:
    """Build a frozen report dataclass named *name* from space-separated *fields*."""
    return make_dataclass(name, fields.split(), frozen=True, eq=False)


GravitySignUnitReport = _report(
    "GravitySignUnitReport",
    "ok coordinate_frame g0_mps2 v_grav_J v_grav_dot_W p_grav_W g_torque_Nm "
    "a_grav_rad_s2 zvcf_rad_s2 grad_fd_residual_Nm power_duality_residual_W "
    "grav_branch_residual_inf closure_residual_inf",
)
DimensionalScalingReport = _report(
    "DimensionalScalingReport",
    "ok v_grav_scale_ratio g_torque_scale_ratio a_grav_scale_ratio "
    "p_grav_scale_ratio max_rel_error",
)
NotationMarkdownAuditReport = _report(
    "NotationMarkdownAuditReport", "ok has_z_up_rh has_positive_g0 has_zvcf_v2"
)


def _potential(plant: GravityAuditPlant, q: Float64Array) -> float:
    """Evaluate gravitational potential energy V_g(q) for *plant* at *q*."""
    r1, r2 = 0.5 * plant.l1_m, 0.5 * plant.l2_m
    q0, q01 = float(q[0]), float(q[0]) + float(q[1])
    arm = plant.m1_kg * r1 * math.sin(q0) + plant.m2_kg * (
        plant.l1_m * math.sin(q0) + r2 * math.sin(q01)
    )
    val = plant.g0_mps2 * arm
    _req(math.isfinite(val), "potential energy overflow")
    return float(_cz(val))


def _operators(plant: GravityAuditPlant, state: GravityAuditState) -> Any:
    """Return planar (ztcf, zvcf, zvbl, a_total, V_g, g(q), M, cond(M)) using scalar g0."""

    def _solve(matrix: Float64Array, rhs: Float64Array) -> Float64Array:
        """Solve via Cholesky factors; LinAlgError propagates if not SPD."""
        factor = np.linalg.cholesky(matrix)  # SPD-verified; LinAlgError propagates
        return np.linalg.solve(factor.T, np.linalg.solve(factor, rhs))

    m1, l1, m2, l2 = plant.m1_kg, plant.l1_m, plant.m2_kg, plant.l2_m
    q, v, g0 = state.q_rad, state.v_rad_s, plant.g0_mps2
    with _guard_numeric("numeric overflow or singular dynamics"):
        r1, r2, c = 0.5 * l1, 0.5 * l2, math.cos(float(q[1]))
        i2 = m2 * l2**2 / 12.0
        m01 = m2 * (r2**2 + l1 * r2 * c) + i2
        m00 = m1 * r1**2 + m1 * l1**2 / 12.0 + m2 * (l1**2 + r2**2 + 2 * l1 * r2 * c) + i2
        mass = np.array([[m00, m01], [m01, m2 * r2**2 + i2]], dtype=np.float64)
        q0, q01 = float(q[0]), float(q[0]) + float(q[1])
        potential = _potential(plant, q)
        g1 = g0 * m2 * r2 * math.cos(q01)
        g_vec = np.array([g0 * (m1 * r1 + m2 * l1) * math.cos(q0) + g1, g1], dtype=np.float64)
        torque = _cz(g_vec)
        cpl = m2 * l1 * r2 * math.sin(float(q[1]))
        bias = np.array([-cpl * (2 * v[0] * v[1] + v[1] ** 2), cpl * v[0] ** 2], dtype=np.float64)
        ztcf, zvcf = _solve(mass, -bias - torque), _solve(mass, state.u_nm)
        zvbl, a_total = _solve(mass, -torque), _solve(mass, -bias - torque + state.u_nm)
        cond_m = float(np.linalg.cond(mass))
    all_fin = all(bool(np.all(np.isfinite(a))) for a in (mass, torque, ztcf, zvcf, zvbl, a_total))
    _req(all_fin and cond_m <= _MAX_COND_M, f"non-finite or ill-conditioned M (cond {cond_m:.3g})")
    return ztcf, zvcf, zvbl, a_total, potential, torque, mass, cond_m


def _fd_grad_potential(plant: GravityAuditPlant, q: Float64Array, eps: float) -> Float64Array:
    """Compute central finite-difference gradient of V_g(q) with step *eps*."""
    return np.array(
        [
            (_potential(plant, q + eps * eye) - _potential(plant, q - eps * eye)) / (2.0 * eps)
            for eye in np.eye(2, dtype=np.float64)
        ],
        dtype=np.float64,
    )


def _rel_tol(cond_m: float, *scales: float) -> float:
    """Compute a relative physics tolerance scaled by *cond_m* and *scales*."""
    return 1e-11 * cond_m * max(1.0, *scales)


def _check_physics_residuals(
    plant: GravityAuditPlant, state: GravityAuditState, eps: float
) -> tuple[Any, ...]:
    """Compute operators and enforce relative physics checks (FD: physics; power: solve)."""
    ztcf, zvcf, zvbl, a_total, potential, torque, mass, cond_m = _operators(plant, state)
    zero = replace(plant, g0_mps2=0.0, gravity_vec_mps2=np.zeros(3, dtype=np.float64))
    ztcf_0, zvcf_0, zvbl_0, *_ = _operators(zero, state)
    with _guard_numeric("numeric overflow in physics residuals"):
        grad_res = _inf(torque - _fd_grad_potential(plant, state.q_rad, eps))
        v_dot = _cz(float(torque @ state.v_rad_s))
        p_grav = _cz(float((mass @ zvbl) @ state.v_rad_s))
        power_res = _cz(abs(v_dot + p_grav))
        branch_res = _inf((ztcf - ztcf_0) - (zvbl - zvbl_0))
        zvcf_grav_res = _inf(zvcf - zvcf_0)
        closure_res = _inf(a_total - (ztcf + zvcf))
    scalars = (grad_res, v_dot, p_grav, power_res, branch_res, zvcf_grav_res, closure_res)
    _req(all(math.isfinite(x) for x in scalars), "non-finite physics residual")
    grad_tol = max(
        1e-11, (eps**2 + 16.0 * _EPS_MACH / eps) * max(1.0, abs(potential), _inf(torque))
    )
    _req(grad_res <= grad_tol, "g(q) must equal grad V_g (central FD)", _SE)
    _req(power_res <= _rel_tol(cond_m, abs(v_dot), abs(p_grav)), "V_g_dot + P_grav != 0", _SE)
    _req(branch_res <= _rel_tol(cond_m, _inf(ztcf), _inf(ztcf_0), _inf(zvbl)), "grav split", _SE)
    _req(zvcf_grav_res <= _rel_tol(cond_m, _inf(zvcf), _inf(zvcf_0)), "zvcf/2 gravity leak", _SE)
    _req(closure_res <= _rel_tol(cond_m, _inf(a_total), _inf(ztcf), _inf(zvcf)), "closure", _SE)
    out = (potential, v_dot, p_grav, torque, _cz(zvbl), _cz(zvcf))
    return (*out, grad_res, power_res, branch_res, closure_res)


def audit_gravity_sign_and_units(
    plant: GravityAuditPlant,
    state: GravityAuditState,
    *,
    units: Mapping[str, str] = CANONICAL_SI_UNITS,
    operator_signatures: Mapping[str, str] = CANONICAL_OPERATOR_SIGNATURES,
    grad_eps_rad: float = 1e-6,
) -> Any:
    """Audit sign/gradient/power/split; frozen report, read-only arrays, +0.0 zeros."""
    _req(isinstance(plant, GravityAuditPlant) and isinstance(state, GravityAuditState), "bad args")
    _req(isinstance(units, Mapping) and dict(units) == CANONICAL_SI_UNITS, "bad units", _UE)
    sigs = operator_signatures
    _req(isinstance(sigs, Mapping) and dict(sigs) == CANONICAL_OPERATOR_SIGNATURES, "bad sigs", _NE)
    eps = cast(float, _num(grad_eps_rad, "grad_eps_rad"))
    _req(1e-8 <= eps <= 1e-3, "grad_eps_rad must be in [1e-8, 1e-3]")
    res = _check_physics_residuals(plant, state, eps)
    return GravitySignUnitReport(True, plant.coordinate_frame, plant.g0_mps2, *res)


def verify_gravity_sign_unit_report(
    plant: GravityAuditPlant,
    state: GravityAuditState,
    report: object,
    *,
    units: Mapping[str, str] = CANONICAL_SI_UNITS,
    operator_signatures: Mapping[str, str] = CANONICAL_OPERATOR_SIGNATURES,
    grad_eps_rad: float = 1e-6,
    rtol: float = 1e-12,
) -> Any:
    """Recompute the gravity audit from inputs and reject forged or tampered reports."""
    _req(isinstance(report, GravitySignUnitReport), "report must be GravitySignUnitReport")
    rec: Any = report
    rtol_f = cast(float, _num(rtol, "rtol"))
    _req(0.0 <= rtol_f <= _MAX_VERIFIER_TOL, "rtol must be in [0, 1e-9]")
    expected = audit_gravity_sign_and_units(
        plant,
        state,
        units=units,
        operator_signatures=operator_signatures,
        grad_eps_rad=grad_eps_rad,
    )
    _req(rec.ok is True, "forged report: ok must be True", _SE)
    _req(rec.coordinate_frame == expected.coordinate_frame, "forged frame", _SE)
    for name in _REPORT_SCALARS + _REPORT_RESIDUALS:
        val = cast(float, _num(getattr(rec, name), name))
        exp = float(getattr(expected, name))
        is_res = name in _REPORT_RESIDUALS
        _req(not is_res or val >= 0.0, f"forged {name}", _SE)
        scale = abs(exp) if is_res else max(1.0, abs(exp))
        _req(abs(val - exp) <= rtol_f * scale + 1e-14, f"forged {name}", _SE)
    for name in ("g_torque_Nm", "a_grav_rad_s2", "zvcf_rad_s2"):
        arr = cast(Float64Array, _num(getattr(rec, name), name, 2))
        exp_arr = cast(Float64Array, getattr(expected, name))
        _req(bool(np.allclose(arr, exp_arr, rtol=rtol_f, atol=1e-14)), f"forged {name}", _SE)
    return expected


def _scale_ratio(scaled: float, base: float) -> float:
    """Scaled/base ratio with the canonical 0/0 -> 1 and x/0 -> inf rules."""
    return 1.0 if base == 0.0 and scaled == 0.0 else _cz(scaled / base) if base else math.inf


def _max_rel_err(scaled: Float64Array, expected: Float64Array, atol: float) -> float:
    """Max elementwise relative error of *scaled* against *expected*."""
    denom = np.maximum(np.abs(expected) + atol, _EPS_MACH)
    err = np.where((scaled == 0.0) & (expected == 0.0), 0.0, np.abs(scaled - expected) / denom)
    return float(np.max(err))


def verify_si_unit_scaling(
    plant: GravityAuditPlant,
    state: GravityAuditState,
    *,
    alpha_m: float,
    alpha_l: float,
    alpha_t: float,
    rtol: float = 1e-12,
    atol: float = 1e-12,
) -> Any:
    """Buckingham-Pi parity under (aM, aL, aT) scaling of (m, l, g0, v) per INV-03."""
    am = cast(float, _num(alpha_m, "alpha_m", positive=True))
    al = cast(float, _num(alpha_l, "alpha_l", positive=True))
    at = cast(float, _num(alpha_t, "alpha_t", positive=True))
    rtol_f, atol_f = cast(float, _num(rtol, "rtol")), cast(float, _num(atol, "atol"))
    _req(0.0 <= rtol_f <= _MAX_VERIFIER_TOL and 0.0 <= atol_f <= _MAX_VERIFIER_TOL, "bad tol")
    base = audit_gravity_sign_and_units(plant, state)
    with _guard_numeric("scaling numeric overflow/underflow"):
        at2, at3, al2 = at * at, at * at * at, al * al
        _req(all(math.isfinite(x) and x > 0.0 for x in (at2, at3, al2)), "scale factor overflow")
        f_v, f_a, f_p = am * al2 / at2, 1.0 / at2, am * al2 / at3
        g0s = plant.g0_mps2 * al / at2
        sm1, sl1 = plant.m1_kg * am, plant.l1_m * al
        sm2, sl2 = plant.m2_kg * am, plant.l2_m * al
        _req(all(math.isfinite(x) for x in (f_v, f_a, f_p, g0s, sm1, sl1, sm2, sl2)), "overflow")
        vec_s = np.array([0.0, 0.0, -g0s], dtype=np.float64)
        sp = GravityAuditPlant(plant.coordinate_frame, sm1, sl1, sm2, sl2, g0s, vec_s)
        v_s = np.asarray(state.v_rad_s / at, dtype=np.float64)
        u_s = np.asarray(state.u_nm * f_v, dtype=np.float64)
        scaled = audit_gravity_sign_and_units(sp, GravityAuditState(state.q_rad, v_s, u_s))
        max_rel = max(
            _max_rel_err(np.array([scaled.v_grav_J]), np.array([base.v_grav_J * f_v]), atol_f),
            _max_rel_err(scaled.g_torque_Nm, base.g_torque_Nm * f_v, atol_f),
            _max_rel_err(scaled.a_grav_rad_s2, base.a_grav_rad_s2 * f_a, atol_f),
            _max_rel_err(np.array([scaled.p_grav_W]), np.array([base.p_grav_W * f_p]), atol_f),
        )
    _req(math.isfinite(max_rel) and max_rel <= max(rtol_f, 1e-12) + atol_f, "scaling failed", _UE)
    return DimensionalScalingReport(
        True,
        _scale_ratio(scaled.v_grav_J, base.v_grav_J),
        _scale_ratio(_inf(scaled.g_torque_Nm), _inf(base.g_torque_Nm)),
        _scale_ratio(_inf(scaled.a_grav_rad_s2), _inf(base.a_grav_rad_s2)),
        _scale_ratio(scaled.p_grav_W, base.p_grav_W),
        _cz(max_rel),
    )


def audit_notation_markdown_gravity(markdown_text: str) -> Any:
    """Future gate (#5911), NOTATION.md not yet conformant: z_up_rh, g_0 > 0, zvcf/2 only."""
    _req(isinstance(markdown_text, str), "markdown_text must be str", _NE)
    _req(_NEG_G0.search(markdown_text) is None, "must not declare a negative g_0", _NE)
    for line in markdown_text.splitlines():
        if "zvcf/1" in line and _LEGACY_ALIAS.search(line) is None:
            raise _NE("zvcf/1 only as the legacy alias (canonical: zvcf/2)")
    has = {"z_up_rh": "z_up_rh" in markdown_text, "g_0": bool(_POS_G0.search(markdown_text))}
    missing = [k for k, ok in {**has, "zvcf/2": "zvcf/2" in markdown_text}.items() if not ok]
    _req(not missing, f"missing decl: {', '.join(missing)}", _NE)
    return NotationMarkdownAuditReport(True, True, True, True)
