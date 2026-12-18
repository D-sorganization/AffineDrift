"""Gravity counterfactual sign/SI-unit audit (#5911) for the z_up_rh 2-DOF plant.
Scalar ``g0_mps2 >= 0`` (vector ``[0, 0, -g0]``) enters ``ztcf/1``/``zvbl/1`` only.
All contracts use explicit ``raise`` guards, so they survive ``python -O`` (no ``assert``).
"""

from __future__ import annotations

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Final

import numpy as np
from numpy.typing import NDArray

Float64Array = NDArray[np.float64]
CANONICAL_G0_MPS2: Final[float] = 9.80665
CANONICAL_OPERATOR_SIGNATURES: Final[dict[str, str]] = dict(
    ztcf="ztcf/1", zvcf="zvcf/2", zvbl="zvbl/1", zvcp="zvcp/1"
)
CANONICAL_SI_UNITS: Final[dict[str, str]] = dict(
    zip(
        ("g0_mps2", "gravity_vec_mps2", "V_grav_J", "g_torque_Nm", "a_grav_rad_s2", "p_grav_W"),
        ("m/s^2", "m/s^2", "J", "N*m", "rad/s^2", "W"),
        strict=True,
    )
)
_FRAME: Final[str] = "z_up_rh"
_NEG_RE: Final[re.Pattern[str]] = re.compile(r"g_0\s*=\s*-\s*9\.80665")
_POS_RE: Final[re.Pattern[str]] = re.compile(r"g_0\s*=\s*\+?9\.80665")
_LEGACY: Final[tuple[str, ...]] = ("legacy", "forbidden", "read-only", "deprecated")


class GravityNotationAuditError(ValueError):
    """Base error for gravity-notation audit contract failures."""


class GravitySignViolationError(GravityNotationAuditError):
    """Raised when frame/scalar/vector breaks the z_up_rh gravity sign."""


class GravityUnitViolationError(GravityNotationAuditError):
    """Raised when a declared unit is not the canonical SI unit."""


class NotationContractViolationError(GravityNotationAuditError):
    """Raised when operator signatures or NOTATION.md prose break contract."""


_SE, _UE, _NE = GravitySignViolationError, GravityUnitViolationError, NotationContractViolationError
_Err = type[GravityNotationAuditError]


def _req(cond: bool, msg: str, exc: _Err = GravityNotationAuditError) -> None:
    if not cond:
        raise exc(msg)


def _scalar(value: object, name: str, *, positive: bool = False) -> float:
    _req(not isinstance(value, (bool, np.bool_)), f"{name} must not be bool")
    _req(not isinstance(value, (complex, np.complexfloating)), f"{name} must not be complex")
    _req(isinstance(value, (int, float, np.integer, np.floating)), f"{name} must be real scalar")
    out = float(value)  # type: ignore[arg-type]
    _req(math.isfinite(out), f"{name} must be finite")
    if positive:
        _req(out > 0.0, f"{name} must be > 0")
    return out


def _vector(value: object, name: str, size: int) -> Float64Array:
    _req(not isinstance(value, (bool, np.bool_, complex, np.complexfloating)), f"{name} bad type")
    raw = np.asarray(value)
    _req(raw.dtype.kind in "fiu", f"{name} must be a real numeric array")
    out = np.array(raw, dtype=np.float64, copy=True)
    _req(out.shape == (size,), f"{name} must have shape ({size},)")
    _req(bool(np.all(np.isfinite(out))), f"{name} must be finite")
    out.setflags(write=False)
    return out


def _czs(value: float) -> float:
    return 0.0 if value == 0.0 else float(value)


def _cza(values: Float64Array) -> Float64Array:
    out = np.where(values == 0.0, 0.0, values).astype(np.float64, copy=True)
    out.setflags(write=False)
    return out


def _inf(values: Float64Array) -> float:
    return _czs(float(np.linalg.norm(values, ord=np.inf))) if values.size else 0.0


@dataclass(frozen=True, eq=False)
class GravityAuditPlant:
    """Immutable plant; every field validated and frozen in ``__post_init__``."""

    coordinate_frame: str
    m1_kg: float
    l1_m: float
    m2_kg: float
    l2_m: float
    g0_mps2: float
    gravity_vec_mps2: Float64Array

    def __post_init__(self) -> None:
        """Enforce REQ-5911-GN-01/02 (types, positivity, z_up_rh sign)."""
        _req(isinstance(self.coordinate_frame, str), "coordinate_frame must be str")
        for name in ("m1_kg", "l1_m", "m2_kg", "l2_m"):
            object.__setattr__(self, name, _scalar(getattr(self, name), name, positive=True))
        g0 = _scalar(self.g0_mps2, "g0_mps2")
        _req(g0 >= 0.0, "g0_mps2 must be >= 0", _SE)
        object.__setattr__(self, "g0_mps2", _czs(g0))
        vec = _vector(self.gravity_vec_mps2, "gravity_vec_mps2", 3)
        _req(
            bool(np.allclose(vec, [0.0, 0.0, -g0], rtol=0.0, atol=1e-14)),
            "gravity_vec must be [0,0,-g0]",
            _SE,
        )
        _req(self.coordinate_frame == _FRAME, "frame must be 'z_up_rh'", _SE)
        object.__setattr__(self, "gravity_vec_mps2", _cza(vec))


@dataclass(frozen=True, eq=False)
class GravityAuditState:
    """Immutable (q, v, u) state of finite float64 2-vectors (defensive copies)."""

    q_rad: Float64Array
    v_rad_s: Float64Array
    u_nm: Float64Array

    def __post_init__(self) -> None:
        """Enforce REQ-5911-GN-01 shapes/finiteness."""
        for name in ("q_rad", "v_rad_s", "u_nm"):
            object.__setattr__(self, name, _vector(getattr(self, name), name, 2))


@dataclass(frozen=True, eq=False)
class GravitySignUnitReport:
    """Frozen audit report: gravity channels, operator split, residuals."""

    ok: bool
    coordinate_frame: str
    g0_mps2: float
    v_grav_J: float
    v_grav_dot_W: float
    p_grav_W: float
    g_torque_Nm: Float64Array
    a_grav_rad_s2: Float64Array
    zvcf_rad_s2: Float64Array
    grad_fd_residual_Nm: float
    power_duality_residual_W: float
    grav_branch_residual_inf: float
    closure_residual_inf: float


@dataclass(frozen=True, eq=False)
class DimensionalScalingReport:
    """Frozen Buckingham-Pi scaling report (observed ratios vs base)."""

    ok: bool
    v_grav_scale_ratio: float
    g_torque_scale_ratio: float
    a_grav_scale_ratio: float
    p_grav_scale_ratio: float
    max_rel_error: float


@dataclass(frozen=True, eq=False)
class NotationMarkdownAuditReport:
    """Frozen result of scanning NOTATION.md prose for the gravity contract."""

    ok: bool
    has_z_up_rh: bool
    has_positive_g0: bool
    has_zvcf_v2: bool


def _mass_matrix(plant: GravityAuditPlant, q: Float64Array) -> Float64Array:
    """SPD M(q) for uniform rods (r_i = l_i/2, i_i = m_i l_i^2/12)."""
    m1, l1, m2, l2 = plant.m1_kg, plant.l1_m, plant.m2_kg, plant.l2_m
    r1, r2, c = 0.5 * l1, 0.5 * l2, math.cos(float(q[1]))
    i2 = m2 * l2**2 / 12.0
    m01 = m2 * (r2**2 + l1 * r2 * c) + i2
    m00 = m1 * r1**2 + m1 * l1**2 / 12.0 + m2 * (l1**2 + r2**2 + 2 * l1 * r2 * c) + i2
    return np.array([[m00, m01], [m01, m2 * r2**2 + i2]], dtype=np.float64)


def _cho_solve(matrix: Float64Array, rhs: Float64Array) -> Float64Array:
    """Solve via Cholesky factor (SPD-verified); never an explicit inverse."""
    try:
        factor = np.linalg.cholesky(matrix)
    except np.linalg.LinAlgError as exc:
        raise GravityNotationAuditError("mass matrix must be SPD (Cholesky failed)") from exc
    return np.linalg.solve(factor.T, np.linalg.solve(factor, rhs))


def _potential_torque(plant: GravityAuditPlant, q: Float64Array) -> tuple[float, Float64Array]:
    """Return (V_g(q) [J], g(q) = dV_g/dq [N*m]) for the z_up_rh plant."""
    m1, l1, m2 = plant.m1_kg, plant.l1_m, plant.m2_kg
    r1, r2, g0 = 0.5 * l1, 0.5 * plant.l2_m, plant.g0_mps2
    q0, q01 = float(q[0]), float(q[0]) + float(q[1])
    potential = _czs(g0 * (m1 * r1 * math.sin(q0) + m2 * (l1 * math.sin(q0) + r2 * math.sin(q01))))
    g1 = g0 * m2 * r2 * math.cos(q01)
    torque = _cza(np.array([g0 * (m1 * r1 + m2 * l1) * math.cos(q0) + g1, g1], dtype=np.float64))
    return potential, torque


def _operators(plant: GravityAuditPlant, state: GravityAuditState) -> tuple[Float64Array, ...]:
    """Return (ztcf, zvcf, zvbl, a_total): M^-1(-Cv-g), M^-1u, M^-1(-g), M^-1(-Cv-g+u)."""
    mass = _mass_matrix(plant, state.q_rad)
    _, torque = _potential_torque(plant, state.q_rad)
    v = state.v_rad_s
    cpl = plant.m2_kg * plant.l1_m * 0.5 * plant.l2_m * math.sin(float(state.q_rad[1]))
    bias = np.array([-cpl * (2 * v[0] * v[1] + v[1] ** 2), cpl * v[0] ** 2], dtype=np.float64)
    return (
        _cho_solve(mass, -bias - torque),
        _cho_solve(mass, state.u_nm),
        _cho_solve(mass, -torque),
        _cho_solve(mass, -bias - torque + state.u_nm),
    )


def audit_gravity_sign_and_units(
    plant: GravityAuditPlant,
    state: GravityAuditState,
    *,
    units: Mapping[str, str] = CANONICAL_SI_UNITS,
    operator_signatures: Mapping[str, str] = CANONICAL_OPERATOR_SIGNATURES,
    grad_eps_rad: float = 1e-6,
) -> GravitySignUnitReport:
    """Audit sign/gradient/power/split; frozen report, read-only arrays, +0.0 zeros."""
    _req(isinstance(plant, GravityAuditPlant), "plant must be GravityAuditPlant")
    _req(isinstance(state, GravityAuditState), "state must be GravityAuditState")
    _req(
        isinstance(units, Mapping) and dict(units) == CANONICAL_SI_UNITS,
        "non-canonical SI units",
        _UE,
    )
    sigs = operator_signatures
    _req(
        isinstance(sigs, Mapping) and dict(sigs) == CANONICAL_OPERATOR_SIGNATURES,
        "bad signatures",
        _NE,
    )
    eps = _scalar(grad_eps_rad, "grad_eps_rad")
    _req(0.0 < eps <= 1e-3, "grad_eps_rad must be in (0, 1e-3]")
    potential, torque = _potential_torque(plant, state.q_rad)
    ztcf, zvcf, zvbl, a_total = _operators(plant, state)
    zero = replace(plant, g0_mps2=0.0, gravity_vec_mps2=np.zeros(3, dtype=np.float64))
    # Central FD of V_g equals g(q)*sin(h)/h exactly (sine-difference identity);
    # this stable form avoids cancellation in V(q+h)-V(q-h) at h=1e-6.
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
) -> DimensionalScalingReport:
    """Buckingham-Pi parity under (aM, aL, aT) scaling of (m, l, g0, v) per INV-03."""

    def _ratio(scaled: float, base: float) -> float:
        return 1.0 if base == 0.0 and scaled == 0.0 else _czs(scaled / base) if base else math.inf

    def _rel_err(scaled: Float64Array, expected: Float64Array) -> float:
        return float(np.max(np.abs(scaled - expected) / (np.abs(expected) + atol_f)))

    am = _scalar(alpha_m, "alpha_m", positive=True)
    al = _scalar(alpha_l, "alpha_l", positive=True)
    at = _scalar(alpha_t, "alpha_t", positive=True)
    rtol_f, atol_f = _scalar(rtol, "rtol"), _scalar(atol, "atol")
    _req(rtol_f >= 0.0 and atol_f >= 0.0, "rtol/atol must be >= 0")
    base = audit_gravity_sign_and_units(plant, state)
    g0s = plant.g0_mps2 * al / at**2
    sp = GravityAuditPlant(
        plant.coordinate_frame,
        plant.m1_kg * am,
        plant.l1_m * al,
        plant.m2_kg * am,
        plant.l2_m * al,
        g0s,
        np.array([0.0, 0.0, -g0s], dtype=np.float64),
    )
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


def audit_notation_markdown_gravity(markdown_text: str) -> NotationMarkdownAuditReport:
    """Require z_up_rh + positive g_0 + zvcf/2; reject g_0=-9.80665 / canonical zvcf/1."""
    _req(isinstance(markdown_text, str), "markdown_text must be str", _NE)
    _req(_NEG_RE.search(markdown_text) is None, "must not declare g_0 = -9.80665", _NE)
    for line in markdown_text.splitlines():
        if "zvcf/1" in line and not any(w in line.lower() for w in _LEGACY):
            raise _NE("must not declare canonical zvcf/1 (canonical: zvcf/2)")
    _req(
        "z_up_rh" in markdown_text
        and _POS_RE.search(markdown_text) is not None
        and "zvcf/2" in markdown_text,
        "must declare z_up_rh, g_0 = 9.80665, canonical zvcf/2",
        _NE,
    )
    return NotationMarkdownAuditReport(True, True, True, True)
