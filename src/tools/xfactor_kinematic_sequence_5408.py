"""X-factor variants, Cheetham stretch, and kinematic-sequence gate (MM-2).

Pure-NumPy/stdlib offline calculations with explicit Design-by-Contract
checks that stay active under ``python -O`` (no ``assert`` statements).
"""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Literal, cast

import numpy as np

SO3_TOL = 1e-10
GIMBAL_TOL = 1e-7
_COMPONENT_KINDS = frozenset({"world_z", "segment_axial", "euclidean_norm"})


class XFactorContractError(ValueError):
    """Raised when a public contract precondition is violated."""


def _require(cond: bool, msg: str) -> None:
    """Raise :class:`XFactorContractError` unless ``cond`` holds.

    Used instead of ``assert`` so every contract stays live under ``python -O``.
    """
    if not cond:
        raise XFactorContractError(msg)


def _canon_zero(val: float) -> float:
    """Collapse ``-0.0`` onto ``0.0`` so equal results compare equal."""
    return 0.0 if val == 0.0 else float(val)


def _as_finite_float(x: object, name: str) -> float:
    """Return ``x`` as a finite real ``float``, rejecting bool and complex first."""
    _require(not isinstance(x, (bool, np.bool_)), f"{name} must not be bool")
    _require(not isinstance(x, (complex, np.complexfloating)), f"{name} must not be complex")
    _require(
        isinstance(x, (int, float, np.integer, np.floating)),
        f"{name} must be a real number, got {type(x).__name__}",
    )
    out = float(x)  # type: ignore[arg-type]
    _require(math.isfinite(out), f"{name} must be finite")
    return _canon_zero(out)


def _as_finite_array(arr: object, name: str, ndim: int) -> np.ndarray:
    """Return ``arr`` as a fresh finite ``float64`` array of exactly ``ndim`` dims.

    Ragged, non-numeric and str/bytes inputs are rejected before coercion so no
    raw ``ValueError``/``TypeError`` escapes the contract.
    """
    _require(arr is not None, f"{name} must not be None")
    _require(not isinstance(arr, (str, bytes)), f"{name} must not be str/bytes")
    _require(isinstance(arr, (np.ndarray, list, tuple)), f"{name} must be an array or sequence")
    try:
        probe = np.asarray(arr)
    except (ValueError, TypeError) as exc:
        raise XFactorContractError(f"{name} is ragged or malformed") from exc
    _require(probe.dtype.kind in "fiu", f"{name} must have real numeric dtype")
    out = np.array(arr, dtype=np.float64, copy=True)
    _require(out.ndim == ndim, f"{name} must be {ndim}-D, got {out.ndim}-D")
    _require(bool(np.all(np.isfinite(out))), f"{name} must be finite")
    return out


def _validate_so3(mat: object, name: str) -> np.ndarray:
    """Return ``mat`` as a rotation matrix, rejecting reflections and drift from SO(3)."""
    rot = _as_finite_array(mat, name, 2)
    _require(rot.shape == (3, 3), f"{name} must have shape (3, 3)")
    resid = float(np.linalg.norm(rot.T @ rot - np.eye(3), ord="fro"))
    _require(resid <= SO3_TOL, f"{name} violates SO(3) orthogonality: {resid:.3e}")
    det = float(np.linalg.det(rot))
    _require(abs(det - 1.0) <= SO3_TOL, f"{name} violates SO(3) det=1: det={det!r}")
    return rot


def _validate_index(idx: object, name: str) -> int:
    """Return ``idx`` as an ``int``, rejecting bool which would silently pass as 0/1."""
    _require(not isinstance(idx, (bool, np.bool_)), f"{name} must not be bool")
    _require(isinstance(idx, (int, np.integer)), f"{name} must be an integer")
    return int(cast("int | np.integer[Any]", idx))


def _as_angle_triple(vals: object, name: str) -> tuple[float, float, float]:
    """Return ``vals`` as three finite degrees, from either an array or a sequence."""
    if isinstance(vals, np.ndarray):
        arr = _as_finite_array(vals, name, 1)
        _require(arr.shape == (3,), f"{name} must have length 3")
        return (float(arr[0]), float(arr[1]), float(arr[2]))
    _require(isinstance(vals, (tuple, list)), f"{name} must be a 3-sequence")
    seq = list(cast(Sequence[object], vals))
    _require(len(seq) == 3, f"{name} must have length 3")
    return (
        _as_finite_float(seq[0], name + "[0]"),
        _as_finite_float(seq[1], name + "[1]"),
        _as_finite_float(seq[2], name + "[2]"),
    )


def _rz(deg: float) -> np.ndarray:
    """Return the active right-handed rotation about the world z-axis."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]], dtype=np.float64)


def _ry(deg: float) -> np.ndarray:
    """Return the active right-handed rotation about the world y-axis."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, 0.0, s], [0.0, 1.0, 0.0], [-s, 0.0, c]], dtype=np.float64)


def _rx(deg: float) -> np.ndarray:
    """Return the active right-handed rotation about the world x-axis."""
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]], dtype=np.float64)


def _zyx(z_deg: float, y_deg: float, x_deg: float) -> np.ndarray:
    """Return ``Rz(z) @ Ry(y) @ Rx(x)``, the yaw-pitch-roll convention used here."""
    return cast(np.ndarray, _rz(z_deg) @ _ry(y_deg) @ _rx(x_deg))


def _helical_axial_deg(rel: np.ndarray) -> float:
    """Return the signed helical-rotation angle (deg) projected on the z axis."""
    cos_th = float(np.clip((np.trace(rel) - 1.0) / 2.0, -1.0, 1.0))
    theta = math.acos(cos_th)
    if theta < 1e-12:
        vec = 0.5 * np.array([rel[2, 1] - rel[1, 2], rel[0, 2] - rel[2, 0], rel[1, 0] - rel[0, 1]])
        return _canon_zero(math.degrees(float(vec[2])))
    sin_th = math.sin(theta)
    if abs(sin_th) > 1e-12:
        axis = np.array([rel[2, 1] - rel[1, 2], rel[0, 2] - rel[2, 0], rel[1, 0] - rel[0, 1]]) / (
            2.0 * sin_th
        )
    else:
        diag = np.sqrt(np.maximum((np.diag(rel) + 1.0) / 2.0, 0.0))
        axis = diag
        if axis[0] >= axis[1] and axis[0] >= axis[2] and axis[0] > 0:
            axis = np.array([axis[0], rel[0, 1] / (2 * axis[0]), rel[0, 2] / (2 * axis[0])])
        elif axis[1] > 0:
            axis = np.array([rel[0, 1] / (2 * axis[1]), axis[1], rel[1, 2] / (2 * axis[1])])
        else:
            axis = np.array([rel[0, 2] / (2 * axis[2]), rel[1, 2] / (2 * axis[2]), axis[2]])
    return _canon_zero(math.degrees(theta * float(axis[2])))


@dataclass(frozen=True)
class CheethamStretchResult:
    """Angle increment between anchor and peak X-factor samples."""

    anchor_idx: int
    peak_idx: int
    delta_deg: float
    unit: Literal["deg"]


@dataclass(frozen=True)
class StretchRateResult:
    """Finite-difference X-factor stretch rate (deg/s)."""

    dt_s: float
    rates_deg_s: tuple[float, ...]
    peak_rate_deg_s: float
    unit: Literal["deg/s"]


@dataclass(frozen=True)
class KinematicSequenceReport:
    """Per-segment component peaks and proximal-to-distal ordering."""

    component_kind: str
    peak_times_s: dict[str, float]
    peak_values_rad_s: dict[str, float]
    is_proximal_to_distal: bool


def build_synthetic_swing_rotations(
    pelvis_zyx_deg: Sequence[float] | np.ndarray,
    thorax_zyx_deg: Sequence[float] | np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    """Build pelvis/thorax orientations ``R = Rz(yaw) Ry(pitch) Rx(roll)``."""
    pz, py, px = _as_angle_triple(pelvis_zyx_deg, "pelvis_zyx_deg")
    tz, ty, tx = _as_angle_triple(thorax_zyx_deg, "thorax_zyx_deg")
    return _zyx(pz, py, px), _zyx(tz, ty, tx)


def evaluate_xfactor_variants(R_pelvis: np.ndarray, R_thorax: np.ndarray) -> dict[str, float]:
    """Compute five deterministic X-factor variants in degrees.

    Variants use ``R_rel = R_pelvis.T @ R_thorax``; all agree on pure yaw.
    """
    rp = _validate_so3(R_pelvis, "R_pelvis")
    rt = _validate_so3(R_thorax, "R_thorax")
    rel = rp.T @ rt
    for den, label in (
        (math.hypot(rel[0, 0], rel[1, 0]), "cardan_zyx_deg"),
        (math.hypot(rel[0, 0], rel[0, 1]), "cardan_xyz_deg"),
    ):
        _require(den >= GIMBAL_TOL, f"{label} ill-defined near gimbal lock")
    py_xy, ty_xy = rp[:2, 1], rt[:2, 1]
    _require(
        bool(np.linalg.norm(py_xy) >= 1e-12 and np.linalg.norm(ty_xy) >= 1e-12),
        "transverse_2d_deg ill-defined: mediolateral axis has no XY projection",
    )
    transverse = math.degrees(
        math.atan2(float(py_xy[0] * ty_xy[1] - py_xy[1] * ty_xy[0]), float(py_xy @ ty_xy))
    )
    normal = rp[:, 2]
    axis = rt[:, 1]
    proj = axis - float(axis @ normal) * normal
    _require(
        bool(np.linalg.norm(proj) >= 1e-12), "vector_projected_deg ill-defined: zero projection"
    )
    pelvis_y = rp[:, 1]
    vec_proj = math.degrees(
        math.atan2(float(np.cross(pelvis_y, proj) @ normal), float(pelvis_y @ proj))
    )
    return {
        "transverse_2d_deg": _canon_zero(transverse),
        "cardan_zyx_deg": _canon_zero(math.degrees(math.atan2(rel[1, 0], rel[0, 0]))),
        "cardan_xyz_deg": _canon_zero(math.degrees(math.atan2(-rel[0, 1], rel[0, 0]))),
        "vector_projected_deg": _canon_zero(vec_proj),
        "helical_axial_deg": _helical_axial_deg(rel),
    }


def _xfactor_array(xfactor_deg: object) -> np.ndarray:
    """Return a sampled X-factor series as a finite 1-D array of length >= 2."""
    arr = _as_finite_array(xfactor_deg, "xfactor_deg", 1)
    _require(arr.shape[0] >= 2, "xfactor_deg must have length >= 2")
    return arr


def compute_cheetham_stretch(
    xfactor_deg: np.ndarray, anchor_idx: int, peak_idx: int, *, unit: str = "deg"
) -> CheethamStretchResult:
    """Return ``X[peak] - X[anchor]`` strictly in degrees (never a rate)."""
    _require(isinstance(unit, str) and unit == "deg", 'unit must be "deg"')
    xf = _xfactor_array(xfactor_deg)
    anchor = _validate_index(anchor_idx, "anchor_idx")
    peak = _validate_index(peak_idx, "peak_idx")
    _require(0 <= anchor < xf.shape[0], "anchor_idx out of range")
    _require(0 <= peak < xf.shape[0], "peak_idx out of range")
    _require(anchor <= peak, "anchor_idx must be <= peak_idx")
    return CheethamStretchResult(
        anchor_idx=anchor,
        peak_idx=peak,
        delta_deg=_canon_zero(float(xf[peak] - xf[anchor])),
        unit="deg",
    )


def compute_xfactor_stretch_rate(
    xfactor_deg: np.ndarray, dt_s: float, *, unit: str = "deg/s"
) -> StretchRateResult:
    """Return finite-difference ``dX/dt`` strictly in deg/s.

    ``peak_rate_deg_s`` is the signed rate of largest magnitude.
    """
    _require(isinstance(unit, str) and unit == "deg/s", 'unit must be "deg/s"')
    dt = _as_finite_float(dt_s, "dt_s")
    _require(dt > 0.0, "dt_s must be > 0")
    xf = _xfactor_array(xfactor_deg)
    rates = tuple(_canon_zero(float(v)) for v in np.diff(xf) / dt)
    peak_rate = max(rates, key=abs)
    return StretchRateResult(dt_s=dt, rates_deg_s=rates, peak_rate_deg_s=peak_rate, unit="deg/s")


def _component_values(
    omega: np.ndarray, kind: str, axes: np.ndarray | None, name: str
) -> np.ndarray:
    """Reduce per-sample angular velocity to the one scalar component being gated."""
    if kind == "world_z":
        return np.array(omega[:, 2], dtype=np.float64, copy=True)
    if kind == "euclidean_norm":
        return cast(np.ndarray, np.linalg.norm(omega, axis=1))
    if axes is None:
        return np.array(omega[:, 2], dtype=np.float64, copy=True)
    norms = np.linalg.norm(axes, axis=1)
    _require(bool(np.all(norms > 0.0)), f"segment_axes[{name}] rows must be non-zero")
    return cast(np.ndarray, np.einsum("ij,ij->i", omega, axes / norms[:, None]))


def validate_kinematic_sequence_peaks(
    segment_omega_rad_s: Mapping[str, np.ndarray],
    time_s: np.ndarray,
    *,
    component_kind: str,
    declared_component: str,
    segment_order: Sequence[str] = ("pelvis", "thorax", "lead_arm", "club"),
    segment_axes: Mapping[str, np.ndarray] | np.ndarray | None = None,
) -> KinematicSequenceReport:
    """Gate peaks on a declared velocity component; report peak times/values.

    For ``segment_axial`` without ``segment_axes``, ``omega`` is read as a
    segment/body frame and its z component is used; with ``segment_axes``
    (per-segment ``(N, 3)`` axes or one shared ``(N, 3)`` array) the world
    omega is projected onto the (normalized) axis.
    """
    _require(isinstance(component_kind, str), "component_kind must be a string")
    _require(isinstance(declared_component, str), "declared_component must be a string")
    _require(component_kind in _COMPONENT_KINDS, f"unknown component_kind: {component_kind!r}")
    _require(
        declared_component in _COMPONENT_KINDS,
        f"unknown declared_component: {declared_component!r}",
    )
    _require(
        component_kind == declared_component,
        "component_kind must equal declared_component",
    )
    _require(
        isinstance(segment_order, (tuple, list)) and len(segment_order) >= 1,
        "segment_order must be a non-empty sequence",
    )
    order = tuple(segment_order)
    _require(all(isinstance(s, str) and s for s in order), "segment names must be strings")
    _require(len(set(order)) == len(order), "segment_order entries must be unique")
    _require(isinstance(segment_omega_rad_s, Mapping), "segment_omega_rad_s must be a mapping")
    _require(
        set(segment_omega_rad_s.keys()) == set(order),
        "segment_omega_rad_s keys must match segment_order exactly",
    )
    times = _as_finite_array(time_s, "time_s", 1)
    _require(times.shape[0] >= 2, "time_s must have length >= 2")
    _require(bool(np.all(np.diff(times) > 0.0)), "time_s must be strictly increasing")
    shared_axes: np.ndarray | None = None
    if isinstance(segment_axes, np.ndarray):
        shared_axes = _as_finite_array(segment_axes, "segment_axes", 2)
        _require(shared_axes.shape == (times.shape[0], 3), "segment_axes shape mismatch")
    elif segment_axes is not None:
        _require(isinstance(segment_axes, Mapping), "segment_axes must be a mapping or array")
    peak_times: dict[str, float] = {}
    peak_values: dict[str, float] = {}
    for seg in order:
        omega = _as_finite_array(segment_omega_rad_s[seg], f"omega[{seg}]", 2)
        _require(omega.shape == (times.shape[0], 3), f"omega[{seg}] shape must be (N, 3)")
        axes: np.ndarray | None = shared_axes
        if isinstance(segment_axes, Mapping):
            _require(seg in segment_axes, f"segment_axes missing {seg!r}")
            axes = _as_finite_array(segment_axes[seg], f"segment_axes[{seg}]", 2)
            _require(axes.shape == omega.shape, f"segment_axes[{seg}] shape mismatch")
        vals = _component_values(omega, component_kind, axes, seg)
        idx = int(np.argmax(vals))
        peak_times[seg] = _canon_zero(float(times[idx]))
        peak_values[seg] = _canon_zero(float(vals[idx]))
    seq_times = [peak_times[s] for s in order]
    proximal = all(b > a for a, b in zip(seq_times, seq_times[1:], strict=False))
    return KinematicSequenceReport(
        component_kind=component_kind,
        peak_times_s=peak_times,
        peak_values_rad_s=peak_values,
        is_proximal_to_distal=bool(proximal),
    )
