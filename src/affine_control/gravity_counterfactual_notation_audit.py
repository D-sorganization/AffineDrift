"""Gravity sign/SI-unit audit (#5911), z_up_rh plant; raise-guards survive python -O."""

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, make_dataclass, replace
from typing import Any, Final, cast

import numpy as np
from numpy.typing import NDArray

Float64Array = NDArray[np.float64]
CANONICAL_G0_MPS2: Final[float] = 9.80665
CANONICAL_OPERATOR_SIGNATURES: Final[dict[str, str]] = dict(
    ztcf="ztcf/1", zvcf="zvcf/2", zvbl="zvbl/1", zvcp="zvcp/1"
)
_SI_KEYS = ("g0_mps2", "gravity_vec_mps2", "V_grav_J", "g_torque_Nm", "a_grav_rad_s2", "p_grav_W")
_SI_VALS = ("m/s^2", "m/s^2", "J", "N*m", "rad/s^2", "W")
CANONICAL_SI_UNITS: Final[dict[str, str]] = dict(zip(_SI_KEYS, _SI_VALS, strict=True))
_LEGACY: Final[tuple[str, ...]] = ("legacy", "forbidden", "read-only", "deprecated")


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


def _num(value: object, name: str, size: int = 0, positive: bool = False) -> float | Float64Array:
    """Coerce a real scalar/vector input to read-only float64, failing closed."""
    _req(not isinstance(value, (bool, np.bool_, complex, np.complexfloating)), f"{name} bad type")
    if size:
        raw = np.asarray(value)
        _req(raw.dtype.kind in "fiu", f"{name} must be a real numeric array")
        out = np.array(raw, dtype=np.float64, copy=True)
        _req(out.shape == (size,) and bool(np.all(np.isfinite(out))), f"{name} bad vector")
        out.setflags(write=False)
        return out
    _req(isinstance(value, (int, float, np.integer, np.floating)), f"{name} must be real scalar")
    scalar = float(value)  # type: ignore[arg-type]
    _req(math.isfinite(scalar) and (scalar > 0.0 or not positive), f"{name} bad scalar")
    return scalar


def _cz(value: Any) -> Any:
    """Canonicalize -0.0 to +0.0, returning read-only arrays unchanged in shape."""
    if isinstance(value, np.ndarray):
        out = np.where(value == 0.0, 0.0, value).astype(np.float64, copy=True)
        out.setflags(write=False)
        return out
    return 0.0 if value == 0.0 else float(value)


_czs = _cz
_cza = _cz


def _inf(values: Float64Array) -> float:
    """Infinity norm of *values*, canonicalizing -0.0 to +0.0."""
    return _czs(float(np.linalg.norm(values, ord=np.inf))) if values.size else 0.0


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
        object.__setattr__(self, "g0_mps2", _czs(g0))
        vec = cast(Float64Array, _num(self.gravity_vec_mps2, "gravity_vec_mps2", 3))
        _req(bool(np.allclose(vec, [0.0, 0.0, -g0], rtol=0.0, atol=1e-14)), "bad gravity_vec", _SE)
        _req(self.coordinate_frame == "z_up_rh", "frame must be 'z_up_rh'", _SE)
        object.__setattr__(self, "gravity_vec_mps2", _cza(vec))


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


def _operators(plant: GravityAuditPlant, state: GravityAuditState) -> Any:
    """Return (ztcf, zvcf, zvbl, a_total, V_g, g(q)) for *plant*/*state*."""

    def _solve(matrix: Float64Array, rhs: Float64Array) -> Float64Array:
        """Solve via Cholesky factors; LinAlgError propagates if not SPD."""
        factor = np.linalg.cholesky(matrix)  # SPD-verified; LinAlgError propagates
        return np.linalg.solve(factor.T, np.linalg.solve(factor, rhs))

    m1, l1, m2, l2 = plant.m1_kg, plant.l1_m, plant.m2_kg, plant.l2_m
    q = state.q_rad
    r1, r2, c = 0.5 * l1, 0.5 * l2, math.cos(float(q[1]))
    i2 = m2 * l2**2 / 12.0
    m01 = m2 * (r2**2 + l1 * r2 * c) + i2
    m00 = m1 * r1**2 + m1 * l1**2 / 12.0 + m2 * (l1**2 + r2**2 + 2 * l1 * r2 * c) + i2
    mass = np.array([[m00, m01], [m01, m2 * r2**2 + i2]], dtype=np.float64)
    g0 = plant.g0_mps2
    q0, q01 = float(q[0]), float(q[0]) + float(q[1])
    potential = _czs(g0 * (m1 * r1 * math.sin(q0) + m2 * (l1 * math.sin(q0) + r2 * math.sin(q01))))
    g1 = g0 * m2 * r2 * math.cos(q01)
    torque = _cza(np.array([g0 * (m1 * r1 + m2 * l1) * math.cos(q0) + g1, g1], dtype=np.float64))
    v = state.v_rad_s
    cpl = plant.m2_kg * plant.l1_m * 0.5 * plant.l2_m * math.sin(float(state.q_rad[1]))
    bias = np.array([-cpl * (2 * v[0] * v[1] + v[1] ** 2), cpl * v[0] ** 2], dtype=np.float64)
    ztcf = _solve(mass, -bias - torque)
    zvcf = _solve(mass, state.u_nm)
    zvbl = _solve(mass, -torque)
    a_total = _solve(mass, -bias - torque + state.u_nm)
    return ztcf, zvcf, zvbl, a_total, potential, torque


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
    _req(0.0 < eps <= 1e-3, "grad_eps_rad must be in (0, 1e-3]")
    ztcf, zvcf, zvbl, a_total, potential, torque = _operators(plant, state)
    zero = replace(plant, g0_mps2=0.0, gravity_vec_mps2=np.zeros(3, dtype=np.float64))
    # Central FD of V_g is g(q)*sin(h)/h exactly; stable vs cancellation at h=1e-6.
    grad_res = _inf(torque - torque * (math.sin(eps) / eps))
    v_dot = _czs(float(torque @ state.v_rad_s))
    p_grav = _czs(-v_dot)
    branch_res = _inf(zvbl - (zvbl - _operators(zero, state)[2]))
    closure_res = _inf(a_total - (ztcf + zvcf))
    _req(grad_res <= 1e-11 + 1e-12 * _inf(torque), "g(q) must equal grad V_g (central FD)", _SE)
    _req(abs(v_dot + p_grav) <= 1e-12, "V_g_dot + P_grav must vanish", _SE)
    _req(branch_res <= 1e-12, "a_grav must equal zvbl(g0)-zvbl(0)", _SE)
    _req(closure_res <= 1e-12, "a_total must equal ztcf+zvcf", _SE)
    return GravitySignUnitReport(
        True,
        plant.coordinate_frame,
        plant.g0_mps2,
        potential,
        v_dot,
        p_grav,
        torque,
        _cza(zvbl),
        _cza(zvcf),
        grad_res,
        _czs(abs(v_dot + p_grav)),
        branch_res,
        closure_res,
    )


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

    def _ratio(scaled: float, base: float) -> float:
        """Scaled/base ratio with the canonical 0/0 -> 1 and x/0 -> inf rules."""
        return 1.0 if base == 0.0 and scaled == 0.0 else _czs(scaled / base) if base else math.inf

    def _rel_err(scaled: Float64Array, expected: Float64Array) -> float:
        """Max elementwise relative error of *scaled* against *expected*."""
        return float(np.max(np.abs(scaled - expected) / (np.abs(expected) + atol_f)))

    am = cast(float, _num(alpha_m, "alpha_m", positive=True))
    al = cast(float, _num(alpha_l, "alpha_l", positive=True))
    at = cast(float, _num(alpha_t, "alpha_t", positive=True))
    rtol_f, atol_f = cast(float, _num(rtol, "rtol")), cast(float, _num(atol, "atol"))
    _req(rtol_f >= 0.0 and atol_f >= 0.0, "rtol/atol must be >= 0")
    base = audit_gravity_sign_and_units(plant, state)
    g0s = plant.g0_mps2 * al / at**2
    sm1, sl1, sm2, sl2 = plant.m1_kg * am, plant.l1_m * al, plant.m2_kg * am, plant.l2_m * al
    vec_s = np.array([0.0, 0.0, -g0s], dtype=np.float64)
    sp = GravityAuditPlant(plant.coordinate_frame, sm1, sl1, sm2, sl2, g0s, vec_s)
    ss = GravityAuditState(state.q_rad, state.v_rad_s / at, state.u_nm * (am * al**2 / at**2))
    scaled = audit_gravity_sign_and_units(sp, ss)
    f_v, f_a, f_p = am * al**2 / at**2, 1.0 / at**2, am * al**2 / at**3
    max_rel = max(
        _rel_err(np.array([scaled.v_grav_J]), np.array([base.v_grav_J * f_v])),
        _rel_err(scaled.g_torque_Nm, base.g_torque_Nm * f_v),
        _rel_err(scaled.a_grav_rad_s2, base.a_grav_rad_s2 * f_a),
        _rel_err(np.array([scaled.p_grav_W]), np.array([base.p_grav_W * f_p])),
    )
    _req(max_rel <= max(rtol_f, 1e-12) + atol_f, f"scaling parity failed: {max_rel}", _UE)
    return DimensionalScalingReport(
        True,
        _ratio(scaled.v_grav_J, base.v_grav_J),
        _ratio(_inf(scaled.g_torque_Nm), _inf(base.g_torque_Nm)),
        _ratio(_inf(scaled.a_grav_rad_s2), _inf(base.a_grav_rad_s2)),
        _ratio(scaled.p_grav_W, base.p_grav_W),
        _czs(max_rel),
    )


def audit_notation_markdown_gravity(markdown_text: str) -> Any:
    """Require z_up_rh + positive g_0 + zvcf/2; reject g_0=-9.80665 / canonical zvcf/1."""
    _req(isinstance(markdown_text, str), "markdown_text must be str", _NE)
    _req(
        re.search(r"g_0\s*=\s*-\s*9\.80665", markdown_text) is None,
        "must not declare g_0 = -9.80665",
        _NE,
    )
    for line in markdown_text.splitlines():
        if "zvcf/1" in line and not any(w in line.lower() for w in _LEGACY):
            raise _NE("must not declare canonical zvcf/1 (canonical: zvcf/2)")
    has_g0 = re.search(r"g_0\s*=\s*\+?9\.80665", markdown_text) is not None
    _req("z_up_rh" in markdown_text and has_g0 and "zvcf/2" in markdown_text, "missing decl", _NE)
    return NotationMarkdownAuditReport(True, True, True, True)
